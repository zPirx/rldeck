// rldeck_engine/src/python_bindings/env_bindings.rs
//
// PyO3 wrappers for the Snake environments.
// This file replaces the old `python_env.rs` and is the only file that
// imports pyo3/numpy — keeping all other modules pure Rust.

use numpy::{IntoPyArray, PyArray1};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};

use crate::features::{
    extract_all, CoreGridConfig, MultiAgentConfig, ObjectiveConfig,
    ScalingWeights, SnakeBodyConfig,
};
use crate::games::snake::{
    config::SnakeConfig,
    multi::MultiSnake,
    single::SingleSnake,
    state::SnakeState,
};

// ---------------------------------------------------------------------------
// Helper: parse Python dicts into Rust config structs
// ---------------------------------------------------------------------------

fn get_f32(dict: &Bound<'_, PyDict>, key: &str, default: f32) -> f32 {
    dict.get_item(key)
        .ok()
        .flatten()
        .and_then(|v| v.extract::<f32>().ok())
        .unwrap_or(default)
}

fn get_i32(dict: &Bound<'_, PyDict>, key: &str, default: i32) -> i32 {
    dict.get_item(key)
        .ok()
        .flatten()
        .and_then(|v| v.extract::<i32>().ok())
        .unwrap_or(default)
}

fn get_bool(dict: &Bound<'_, PyDict>, key: &str, default: bool) -> bool {
    dict.get_item(key)
        .ok()
        .flatten()
        .and_then(|v| v.extract::<bool>().ok())
        .unwrap_or(default)
}

/// Public alias used by vec_env_bindings.
pub fn parse_snake_config_pub(
    env_cfg: &Bound<'_, PyDict>,
    rs_cfg:  &Bound<'_, PyDict>,
) -> SnakeConfig {
    parse_snake_config(env_cfg, rs_cfg)
}

fn parse_snake_config(env_cfg: &Bound<'_, PyDict>, rs_cfg: &Bound<'_, PyDict>) -> SnakeConfig {
    SnakeConfig {
        grid_w:                  get_i32(env_cfg, "grid_w", 10),
        grid_h:                  get_i32(env_cfg, "grid_h", 10),
        reward_food:             get_f32(rs_cfg, "reward_food",             10.0),
        reward_death:            get_f32(rs_cfg, "reward_death",           -10.0),
        reward_step:             get_f32(rs_cfg, "reward_step",              0.0),
        reward_closer:           get_f32(rs_cfg, "reward_closer",            0.1),
        reward_further:          get_f32(rs_cfg, "reward_further",          -0.1),
        max_steps_food_factor:   get_f32(rs_cfg, "max_steps_food_factor",    2.5),
        curriculum_start_length: get_i32(rs_cfg, "curriculum_start_length",   3),
        reward_win:              get_f32(rs_cfg, "reward_win",               1.0),
        reward_lose:             get_f32(rs_cfg, "reward_lose",             -1.0),
        reward_draw:             get_f32(rs_cfg, "reward_draw",             -0.5),
    }
}

/// Parse the feature_config PyList to extract weights and per-extractor bools.
/// Public alias used by vec_env_bindings.
pub fn parse_feature_config_pub(
    feature_list: &Bound<'_, PyList>,
) -> (ScalingWeights, CoreGridConfig, ObjectiveConfig, SnakeBodyConfig, MultiAgentConfig) {
    parse_feature_config(feature_list)
}

fn parse_feature_config(
    feature_list: &Bound<'_, PyList>,
) -> (ScalingWeights, CoreGridConfig, ObjectiveConfig, SnakeBodyConfig, MultiAgentConfig) {
    let mut weights  = ScalingWeights::default();
    let mut grid_cfg = CoreGridConfig::default();
    let mut obj_cfg  = ObjectiveConfig::default();
    let mut body_cfg = SnakeBodyConfig::default();
    let mut multi_cfg = MultiAgentConfig::default();

    // The first item may be a FeatureScalingWrapper dict containing weights +
    // a nested "extractors" list, OR the list may be flat extractor dicts.
    // We handle both layouts.
    for i in 0..feature_list.len() {
        let Ok(item) = feature_list.get_item(i) else { continue };
        let Ok(item_dict) = item.downcast::<PyDict>() else { continue };

        // Check if this is a top-level wrapper with nested extractors
        if let Ok(Some(params_raw)) = item_dict.get_item("params") {
            if let Ok(params) = params_raw.downcast::<PyDict>() {
                // Read scaling weights if present
                if let Some(v) = params.get_item("grid_weight").ok().flatten() {
                    if let Ok(f) = v.extract::<f32>() { weights.grid = f; }
                }
                if let Some(v) = params.get_item("body_weight").ok().flatten() {
                    if let Ok(f) = v.extract::<f32>() { weights.body = f; }
                }
                if let Some(v) = params.get_item("objective_weight").ok().flatten() {
                    if let Ok(f) = v.extract::<f32>() { weights.objective = f; }
                }
                if let Some(v) = params.get_item("multi_weight").ok().flatten() {
                    if let Ok(f) = v.extract::<f32>() { weights.multi = f; }
                }

                // Walk nested extractors
                if let Ok(Some(exts_raw)) = params.get_item("extractors") {
                    if let Ok(exts) = exts_raw.downcast::<PyList>() {
                        apply_extractor_params(exts, &mut grid_cfg, &mut obj_cfg,
                                               &mut body_cfg, &mut multi_cfg);
                    }
                }
            }
        }

        // Also treat item as a direct extractor (flat list case)
        if let Ok(Some(t_raw)) = item_dict.get_item("type") {
            if let Ok(t) = t_raw.extract::<String>() {
                if let Ok(Some(p_raw)) = item_dict.get_item("params") {
                    if let Ok(p) = p_raw.downcast::<PyDict>() {
                        apply_single_extractor(&t, p, &mut grid_cfg, &mut obj_cfg,
                                               &mut body_cfg, &mut multi_cfg);
                    }
                } else {
                    let empty_dict = pyo3::types::PyDict::new_bound(feature_list.py());
                    apply_single_extractor(&t, &empty_dict, &mut grid_cfg, &mut obj_cfg,
                                           &mut body_cfg, &mut multi_cfg);
                }
            }
        }
    }

    (weights, grid_cfg, obj_cfg, body_cfg, multi_cfg)
}

fn apply_extractor_params(
    exts: &Bound<'_, PyList>,
    grid_cfg:  &mut CoreGridConfig,
    obj_cfg:   &mut ObjectiveConfig,
    body_cfg:  &mut SnakeBodyConfig,
    multi_cfg: &mut MultiAgentConfig,
) {
    for i in 0..exts.len() {
        let Ok(ext) = exts.get_item(i) else { continue };
        let Ok(ext_dict) = ext.downcast::<PyDict>() else { continue };
        let Ok(Some(t_raw)) = ext_dict.get_item("type") else { continue };
        let Ok(t) = t_raw.extract::<String>() else { continue };
        if let Ok(Some(p_raw)) = ext_dict.get_item("params") {
            if let Ok(p) = p_raw.downcast::<PyDict>() {
                apply_single_extractor(&t, p, grid_cfg, obj_cfg, body_cfg, multi_cfg);
            }
        } else {
            let empty_dict = pyo3::types::PyDict::new_bound(exts.py());
            apply_single_extractor(&t, &empty_dict, grid_cfg, obj_cfg, body_cfg, multi_cfg);
        }
    }
}

fn apply_single_extractor(
    ext_type:  &str,
    params:    &Bound<'_, PyDict>,
    grid_cfg:  &mut CoreGridConfig,
    obj_cfg:   &mut ObjectiveConfig,
    body_cfg:  &mut SnakeBodyConfig,
    multi_cfg: &mut MultiAgentConfig,
) {
    match ext_type {
        "CoreGrid-v1" => {
            grid_cfg.use_danger_features   = get_bool(params, "use_danger_features",          true);
            grid_cfg.use_direction_one_hot = get_bool(params, "use_direction_one_hot",        true);
            grid_cfg.use_wall_raycast_8way = get_bool(params, "use_wall_raycast_8_way_normalized", true);
        }
        "Objective-v1" => {
            obj_cfg.use_relative_pos  = get_bool(params, "use_objective_relative_pos_normalized", true);
            obj_cfg.use_angle_sin_cos = get_bool(params, "use_objective_angle_sin_cos",           true);
            obj_cfg.use_pathfinding   = get_bool(params, "use_pathfinding_to_objective_exists",    true);
        }
        "SnakeBody-v1" => {
            body_cfg.use_tail_distance            = get_bool(params, "use_tail_distance_normalized",    true);
            body_cfg.use_body_awareness_immediate = get_bool(params, "use_body_awareness_immediate",    true);
            body_cfg.use_length_normalized        = get_bool(params, "use_snake_length_normalized",     true);
            body_cfg.use_steps_normalized         = get_bool(params, "use_steps_since_food_normalized", true);
            body_cfg.use_body_raycast_8way        = get_bool(params, "use_body_raycast_8_way_normalized", true);
            body_cfg.use_available_space          = get_bool(params, "use_available_space_norm",        true);
            body_cfg.use_path_to_tail             = get_bool(params, "use_pathfinding_to_tail_exists",  false);
        }
        "MultiAgent-v1" => {
            multi_cfg.use_opponent_relative_pos       = get_bool(params, "use_opponent_relative_pos",       true);
            multi_cfg.use_opponent_direction_one_hot  = get_bool(params, "use_opponent_direction_one_hot",  true);
            multi_cfg.use_opponent_head_dist_norm     = get_bool(params, "use_opponent_head_dist_norm",     true);
        }
        _ => {} // Unknown extractor type — silently skip
    }
}

// ---------------------------------------------------------------------------
// Capsule for lookahead / MCTS state snapshots
// ---------------------------------------------------------------------------

#[pyclass(name = "SnakeStateCapsule")]
pub struct SnakeStateCapsule(pub SnakeState);

// ---------------------------------------------------------------------------
// RustSnakeSingleEnv
// ---------------------------------------------------------------------------

#[pyclass(name = "RustSnakeSingleEnv")]
pub struct RustSnakeSingleEnv {
    game:      SingleSnake,
    weights:   ScalingWeights,
    grid_cfg:  CoreGridConfig,
    obj_cfg:   ObjectiveConfig,
    body_cfg:  SnakeBodyConfig,
    multi_cfg: MultiAgentConfig,
}

#[pymethods]
impl RustSnakeSingleEnv {
    #[new]
    pub fn new(
        env_config:     &Bound<'_, PyDict>,
        ruleset_config: &Bound<'_, PyDict>,
        feature_config: &Bound<'_, PyList>,
    ) -> PyResult<Self> {
        let config = parse_snake_config(env_config, ruleset_config);
        let (weights, grid_cfg, obj_cfg, body_cfg, multi_cfg) =
            parse_feature_config(feature_config);
        Ok(Self {
            game: SingleSnake::new(config, 42),
            weights,
            grid_cfg,
            obj_cfg,
            body_cfg,
            multi_cfg,
        })
    }

    // ------------------------------------------------------------------
    // Core step/reset
    // ------------------------------------------------------------------

    pub fn reset_and_extract<'py>(
        &mut self,
        py: Python<'py>,
        seed: u64,
    ) -> PyResult<Bound<'py, PyArray1<f32>>> {
        self.game.reset(seed);
        Ok(self.extract_features().into_pyarray_bound(py))
    }

    pub fn step_and_extract<'py>(
        &mut self,
        py: Python<'py>,
        action: i32,
    ) -> PyResult<(Bound<'py, PyArray1<f32>>, f32, bool, PyObject)> {
        let (reward, done, reason) = py.allow_threads(|| self.game.step(action));
        let obs = self.extract_features().into_pyarray_bound(py);

        let info = PyDict::new_bound(py);
        info.set_item("termination_reason", reason)?;
        info.set_item("score", self.game.state.score)?;

        Ok((obs, reward, done, info.into()))
    }

    // ------------------------------------------------------------------
    // Curriculum
    // ------------------------------------------------------------------

    pub fn set_curriculum_start_length(&mut self, length: i32) {
        self.game.set_curriculum_length(length);
    }

    // ------------------------------------------------------------------
    // Lookahead (MCTS) support
    // ------------------------------------------------------------------

    pub fn clone_game_state(&self) -> SnakeStateCapsule {
        SnakeStateCapsule(self.game.clone_state())
    }

    pub fn restore_game_state(&mut self, capsule: &SnakeStateCapsule) {
        self.game.restore_state(capsule.0.clone());
    }

    // ------------------------------------------------------------------
    // Render state — consumed by FastAPI /ws/arena
    // ------------------------------------------------------------------

    pub fn get_render_state<'py>(&self, py: Python<'py>) -> PyResult<PyObject> {
        let json_val = self.game.get_render_state();
        json_to_pyobject(py, &json_val)
    }

    // ------------------------------------------------------------------
    // Private
    // ------------------------------------------------------------------

    fn extract_features(&self) -> Vec<f32> {
        let state = &self.game.state;
        let max_steps = self.game.config.max_steps() as f32;
        extract_all(
            state,
            state.food,
            None,
            self.game.config.grid_w,
            self.game.config.grid_h,
            max_steps,
            &self.grid_cfg,
            &self.obj_cfg,
            &self.body_cfg,
            &self.multi_cfg,
            &self.weights,
        )
    }
}

// ---------------------------------------------------------------------------
// RustSnakeMultiEnv
// ---------------------------------------------------------------------------

#[pyclass(name = "RustSnakeMultiEnv")]
pub struct RustSnakeMultiEnv {
    game:      MultiSnake,
    weights:   ScalingWeights,
    grid_cfg:  CoreGridConfig,
    obj_cfg:   ObjectiveConfig,
    body_cfg:  SnakeBodyConfig,
    multi_cfg: MultiAgentConfig,
}

#[pymethods]
impl RustSnakeMultiEnv {
    #[new]
    pub fn new(
        env_config:     &Bound<'_, PyDict>,
        ruleset_config: &Bound<'_, PyDict>,
        feature_config: &Bound<'_, PyList>,
    ) -> PyResult<Self> {
        let config = parse_snake_config(env_config, ruleset_config);
        let n_agents = get_i32(env_config, "num_agents", 2) as usize;
        let (weights, grid_cfg, obj_cfg, body_cfg, multi_cfg) =
            parse_feature_config(feature_config);
        Ok(Self {
            game: MultiSnake::new(config, n_agents, 42),
            weights,
            grid_cfg,
            obj_cfg,
            body_cfg,
            multi_cfg,
        })
    }

    pub fn reset_and_extract<'py>(
        &mut self,
        py: Python<'py>,
        seed: u64,
    ) -> PyResult<Vec<Bound<'py, PyArray1<f32>>>> {
        self.game.reset(seed);
        Ok(self.extract_all_features()
            .into_iter()
            .map(|f| f.into_pyarray_bound(py))
            .collect())
    }

    pub fn step_and_extract<'py>(
        &mut self,
        py: Python<'py>,
        actions: Vec<i32>,
    ) -> PyResult<(Vec<Bound<'py, PyArray1<f32>>>, Vec<f32>, bool, PyObject)> {
        let (rewards, done, reason) =
            py.allow_threads(|| self.game.step(&actions));

        let obs: Vec<_> = self
            .extract_all_features()
            .into_iter()
            .map(|f| f.into_pyarray_bound(py))
            .collect();

        let winner = if rewards[0] > rewards[1] {
            0i32
        } else if rewards[1] > rewards[0] {
            1
        } else {
            -1
        };

        let info = PyDict::new_bound(py);
        info.set_item("termination_reason", reason)?;
        info.set_item("winner", winner)?;

        Ok((obs, rewards, done, info.into()))
    }

    pub fn set_curriculum_start_length(&mut self, length: i32) {
        self.game.set_curriculum_length(length);
    }

    pub fn get_render_state<'py>(&self, py: Python<'py>) -> PyResult<PyObject> {
        let json_val = self.game.get_render_state();
        json_to_pyobject(py, &json_val)
    }

    fn extract_all_features(&self) -> Vec<Vec<f32>> {
        let n = self.game.n_agents;
        let max_steps = self.game.config.max_steps() as f32;

        (0..n)
            .map(|i| {
                let state = &self.game.snakes[i];
                let opp_idx = 1 - i;
                let opp = if self.game.snakes[opp_idx].alive {
                    Some((
                        &self.game.snakes[opp_idx].body,
                        self.game.snakes[opp_idx].direction,
                    ))
                } else {
                    None
                };

                let _head = if state.body.is_empty() {
                    crate::core::grid::Point::new(-1, -1)
                } else {
                    state.head()
                };

                extract_all(
                    state,
                    self.game.food,
                    opp,
                    self.game.config.grid_w,
                    self.game.config.grid_h,
                    max_steps,
                    &self.grid_cfg,
                    &self.obj_cfg,
                    &self.body_cfg,
                    &self.multi_cfg,
                    &self.weights,
                )
            })
            .collect()
    }
}

// ---------------------------------------------------------------------------
// Registration
// ---------------------------------------------------------------------------

pub fn register(_py: Python, m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<RustSnakeSingleEnv>()?;
    m.add_class::<RustSnakeMultiEnv>()?;
    m.add_class::<SnakeStateCapsule>()?;
    Ok(())
}

// ---------------------------------------------------------------------------
// Helper: serde_json::Value → Python dict/list/scalar
// ---------------------------------------------------------------------------

fn json_to_pyobject(py: Python, val: &serde_json::Value) -> PyResult<PyObject> {
    match val {
        serde_json::Value::Null    => Ok(py.None()),
        serde_json::Value::Bool(b) => Ok(b.into_py(py)),
        serde_json::Value::Number(n) => {
            if let Some(i) = n.as_i64() {
                Ok(i.into_py(py))
            } else {
                Ok(n.as_f64().unwrap_or(0.0).into_py(py))
            }
        }
        serde_json::Value::String(s) => Ok(s.clone().into_py(py)),
        serde_json::Value::Array(arr) => {
            let list = PyList::empty_bound(py);
            for item in arr {
                list.append(json_to_pyobject(py, item)?)?;
            }
            Ok(list.into())
        }
        serde_json::Value::Object(map) => {
            let dict = PyDict::new_bound(py);
            for (k, v) in map {
                dict.set_item(k, json_to_pyobject(py, v)?)?;
            }
            Ok(dict.into())
        }
    }
}
