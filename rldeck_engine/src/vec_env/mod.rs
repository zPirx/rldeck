// rldeck_engine/src/vec_env/mod.rs
//
// RustVecEnv: N SingleSnake environments stepped in parallel via rayon.
//
// One FFI crossing per batch instead of N crossings via ThreadPoolExecutor.
// Termination reasons encoded as i32: 0=running 1=wall 2=self 3=timeout

use numpy::{IntoPyArray, PyArray1, PyArray2, PyArrayMethods};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};
use rayon::prelude::*;
use std::sync::Mutex;

use crate::features::{
    extract_all, CoreGridConfig, MultiAgentConfig, ObjectiveConfig,
    ScalingWeights, SnakeBodyConfig,
};
use crate::games::snake::{config::SnakeConfig, single::SingleSnake};
use crate::python_bindings::env_bindings::{
    parse_feature_config_pub, parse_snake_config_pub,
};

// ---------------------------------------------------------------------------
// Per-environment slot
// ---------------------------------------------------------------------------

struct EnvSlot {
    game:      SingleSnake,
    episode:   u64,
    seed_base: u64,
}

impl EnvSlot {
    fn new(config: SnakeConfig, idx: usize, seed_offset: u64) -> Self {
        let seed_base = seed_offset + (idx as u64) * 10_000;
        let mut slot = Self {
            game: SingleSnake::new(config, seed_base),
            episode: 0,
            seed_base,
        };
        slot.game.reset(seed_base);
        slot
    }

    fn current_seed(&self) -> u64 {
        self.seed_base + self.episode
    }
}

// ---------------------------------------------------------------------------
// RustVecEnv
// ---------------------------------------------------------------------------

#[pyclass(name = "RustVecEnv")]
pub struct RustVecEnv {
    slots:     Vec<Mutex<EnvSlot>>,
    n_envs:    usize,
    weights:   ScalingWeights,
    grid_cfg:  CoreGridConfig,
    obj_cfg:   ObjectiveConfig,
    body_cfg:  SnakeBodyConfig,
    multi_cfg: MultiAgentConfig,
    grid_w:    i32,
    grid_h:    i32,
    max_steps: f32,
}

#[pymethods]
impl RustVecEnv {
    #[new]
    pub fn new(
        n_envs:         usize,
        env_config:     &Bound<'_, PyDict>,
        ruleset_config: &Bound<'_, PyDict>,
        feature_config: &Bound<'_, PyList>,
        seed_offset:    u64,
    ) -> PyResult<Self> {
        let config = parse_snake_config_pub(env_config, ruleset_config);
        let (weights, grid_cfg, obj_cfg, body_cfg, multi_cfg) =
            parse_feature_config_pub(feature_config);

        let grid_w    = config.grid_w;
        let grid_h    = config.grid_h;
        let max_steps = config.max_steps() as f32;

        let slots: Vec<Mutex<EnvSlot>> = (0..n_envs)
            .map(|i| Mutex::new(EnvSlot::new(config.clone(), i, seed_offset)))
            .collect();

        Ok(Self { slots, n_envs, weights, grid_cfg, obj_cfg,
                  body_cfg, multi_cfg, grid_w, grid_h, max_steps })
    }

    /// Reset every env and return initial observations [n_envs, obs_dim].
    pub fn reset_all<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Bound<'py, PyArray2<f32>>> {
        let obs_vecs: Vec<Vec<f32>> = py.allow_threads(|| {
            self.slots
                .par_iter()
                .map(|slot| {
                    let mut s = slot.lock().unwrap();
                    let seed = s.current_seed();
                    s.game.reset(seed);
                    self.extract_obs(&s.game)
                })
                .collect()
        });
        self.vecs_to_numpy2(py, obs_vecs)
    }

    /// Step all N envs in one call. Auto-resets done envs.
    ///
    /// Returns
    /// -------
    /// obs          : float32 [n_envs, obs_dim]
    /// rewards      : float32 [n_envs]
    /// dones        : float32 [n_envs]   1.0 = done
    /// scores       : int32   [n_envs]   post-reset score (0 for done envs)
    /// reason_codes : int32   [n_envs]   0=running 1=wall 2=self 3=timeout
    pub fn step<'py>(
        &self,
        py: Python<'py>,
        actions: numpy::PyReadonlyArray1<i32>,
    ) -> PyResult<(
        Bound<'py, PyArray2<f32>>,
        Bound<'py, PyArray1<f32>>,
        Bound<'py, PyArray1<f32>>,
        Bound<'py, PyArray1<i32>>,
        Bound<'py, PyArray1<i32>>,
    )> {
        let actions_slice = actions.as_slice()?;

        let results: Vec<(Vec<f32>, f32, f32, i32, i32)> = py.allow_threads(|| {
            self.slots
                .par_iter()
                .zip(actions_slice.par_iter())
                .map(|(slot, &action)| {
                    let mut s = slot.lock().unwrap();
                    let (reward, done, reason) = s.game.step(action);

                    let reason_code: i32 = match reason {
                        "wall_collision" => 1,
                        "self_collision" => 2,
                        "timeout"        => 3,
                        _                => 0,
                    };

                    let final_score = s.game.state.score;

                    if done {
                        s.episode += 1;
                        let seed = s.current_seed();
                        s.game.reset(seed);
                    }

                    let obs   = self.extract_obs(&s.game);
                    (obs, reward, if done { 1.0f32 } else { 0.0f32 }, final_score, reason_code)
                })
                .collect()
        });

        let obs_dim  = results.first().map(|r| r.0.len()).unwrap_or(0);
        let mut obs_flat = Vec::with_capacity(self.n_envs * obs_dim);
        let mut rewards  = Vec::with_capacity(self.n_envs);
        let mut dones    = Vec::with_capacity(self.n_envs);
        let mut scores   = Vec::with_capacity(self.n_envs);
        let mut reasons  = Vec::with_capacity(self.n_envs);

        for (obs, rew, done, score, rc) in results {
            obs_flat.extend_from_slice(&obs);
            rewards.push(rew);
            dones.push(done);
            scores.push(score);
            reasons.push(rc);
        }

        let obs_np = obs_flat
            .into_pyarray_bound(py)
            .reshape([self.n_envs, obs_dim])
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;

        Ok((
            obs_np,
            rewards.into_pyarray_bound(py),
            dones.into_pyarray_bound(py),
            scores.into_pyarray_bound(py),
            reasons.into_pyarray_bound(py),
        ))
    }

    pub fn set_curriculum_length(&self, length: i32) {
        for slot in &self.slots {
            let mut s = slot.lock().unwrap();
            s.game.set_curriculum_length(length);
        }
    }

    pub fn n_envs(&self) -> usize { self.n_envs }

    pub fn obs_dim(&self) -> usize {
        let s = self.slots[0].lock().unwrap();
        self.extract_obs(&s.game).len()
    }

    pub fn __repr__(&self) -> String {
        format!("RustVecEnv(n_envs={}, grid={}x{}, obs_dim={})",
                self.n_envs, self.grid_w, self.grid_h, self.obs_dim())
    }
}

// Plain impl — not visible to PyO3, parameters can be any Rust type.
impl RustVecEnv {
    fn extract_obs(&self, game: &SingleSnake) -> Vec<f32> {
        let state = &game.state;
        extract_all(state, state.food, None,
                    self.grid_w, self.grid_h, self.max_steps,
                    &self.grid_cfg, &self.obj_cfg,
                    &self.body_cfg, &self.multi_cfg, &self.weights)
    }

    fn vecs_to_numpy2<'py>(
        &self,
        py:   Python<'py>,
        vecs: Vec<Vec<f32>>,
    ) -> PyResult<Bound<'py, PyArray2<f32>>> {
        let obs_dim = vecs.first().map(|v| v.len()).unwrap_or(0);
        let mut flat = Vec::with_capacity(self.n_envs * obs_dim);
        for v in vecs { flat.extend_from_slice(&v); }
        flat.into_pyarray_bound(py)
            .reshape([self.n_envs, obs_dim])
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))
    }
}

unsafe impl Send for RustVecEnv {}
unsafe impl Sync for RustVecEnv {}
