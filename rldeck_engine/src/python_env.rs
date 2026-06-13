use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};
use numpy::{PyArray1, IntoPyArray};
use crate::snake::single::SingleSnake;
use crate::snake::multi::MultiSnake;
use crate::snake::{SnakeState, SnakeConfig};
use crate::features::{extract_all_scaled, ScalingWeights};
use crate::features::core_grid::CoreGridConfig;
use crate::features::objective::ObjectiveConfig;
use crate::features::snake_body::SnakeBodyConfig;
use crate::features::multi_agent::MultiAgentConfig;

fn get_f32(dict: &Bound<'_, PyDict>, key: &str, default: f32) -> f32 {
    if let Ok(Some(val)) = dict.get_item(key) {
        if let Ok(v) = val.extract::<f32>() { return v; }
    }
    default
}

fn get_i32(dict: &Bound<'_, PyDict>, key: &str, default: i32) -> i32 {
    if let Ok(Some(val)) = dict.get_item(key) {
        if let Ok(v) = val.extract::<i32>() { return v; }
    }
    default
}

fn get_bool(dict: &Bound<'_, PyDict>, key: &str, default: bool) -> bool {
    if let Ok(Some(val)) = dict.get_item(key) {
        if let Ok(v) = val.extract::<bool>() { return v; }
    }
    default
}

#[pyclass(name = "SnakeStateCapsule")]
pub struct SnakeStateCapsule(pub SnakeState);

#[pyclass(name = "RustSnakeSingleEnv")]
pub struct RustSnakeSingleEnv {
    game: SingleSnake,
    weights: ScalingWeights,
    grid_cfg: CoreGridConfig,
    obj_cfg: ObjectiveConfig,
    body_cfg: SnakeBodyConfig,
    multi_cfg: MultiAgentConfig,
}

#[pymethods]
impl RustSnakeSingleEnv {
    #[new]
    pub fn new(
        env_config: &Bound<'_, PyDict>,
        ruleset_config: &Bound<'_, PyDict>,
        _feature_config: &Bound<'_, PyList>
    ) -> PyResult<Self> {
        let grid_w = get_i32(env_config, "grid_w", 10);
        let grid_h = get_i32(env_config, "grid_h", 10);

        let reward_food = get_f32(ruleset_config, "reward_food", 10.0);
        let reward_death = get_f32(ruleset_config, "reward_death", -10.0);
        let reward_step = get_f32(ruleset_config, "reward_step", 0.0);
        let reward_closer = get_f32(ruleset_config, "reward_closer", 0.1);
        let reward_further = get_f32(ruleset_config, "reward_further", -0.1);
        let max_steps_food_factor = get_f32(ruleset_config, "max_steps_food_factor", 2.5);
        let curriculum_start_length = get_i32(ruleset_config, "curriculum_start_length", 3);
        let reward_win = get_f32(ruleset_config, "reward_win", 10.0);
        let reward_lose = get_f32(ruleset_config, "reward_lose", -10.0);
        let reward_draw = get_f32(ruleset_config, "reward_draw", -0.5);

        let config = SnakeConfig {
            grid_w, grid_h,
            reward_food, reward_death, reward_step,
            reward_closer, reward_further, max_steps_food_factor,
            curriculum_start_length, reward_win, reward_lose, reward_draw
        };

        let mut weights = ScalingWeights { grid_weight: 1.0, body_weight: 1.0, objective_weight: 1.0, multi_weight: 1.0 };
        let mut grid_cfg = CoreGridConfig { use_danger_features: true, use_direction_one_hot: true, use_wall_raycast_8way: true };
        let mut obj_cfg = ObjectiveConfig { use_relative_pos: true, use_angle_sin_cos: true, use_pathfinding: true };
        let mut body_cfg = SnakeBodyConfig { use_tail_distance: true, use_immediate_danger: true, use_length_normalized: true, use_steps_normalized: true, use_body_raycast_8way: true, use_available_space: true, use_path_to_tail: false };
        let mut multi_cfg = MultiAgentConfig { use_opponent_relative_pos: true, use_opponent_direction_one_hot: true, use_opponent_head_dist_norm: true };

        if let Ok(item0) = _feature_config.get_item(0) {
            if let Ok(dict0) = item0.downcast::<PyDict>() {
                if let Ok(Some(params)) = dict0.get_item("params") {
                    if let Ok(params_dict) = params.downcast::<PyDict>() {
                        weights.grid_weight = get_f32(params_dict, "grid_weight", 1.0);
                        weights.body_weight = get_f32(params_dict, "body_weight", 1.0);
                        weights.objective_weight = get_f32(params_dict, "objective_weight", 1.0);
                        weights.multi_weight = get_f32(params_dict, "multi_weight", 1.0);

                        if let Ok(Some(extractors)) = params_dict.get_item("extractors") {
                            if let Ok(ext_list) = extractors.downcast::<PyList>() {
                                for i in 0..ext_list.len() {
                                    if let Ok(ext_item) = ext_list.get_item(i) {
                                        if let Ok(ext_dict) = ext_item.downcast::<PyDict>() {
                                            if let Ok(Some(t)) = ext_dict.get_item("type") {
                                                if let Ok(t_str) = t.extract::<String>() {
                                                    if let Ok(Some(p)) = ext_dict.get_item("params") {
                                                        if let Ok(p_dict) = p.downcast::<PyDict>() {
                                                            match t_str.as_str() {
                                                                "CoreGrid-v1" => {
                                                                    grid_cfg.use_danger_features = get_bool(p_dict, "use_danger_features", true);
                                                                    grid_cfg.use_direction_one_hot = get_bool(p_dict, "use_direction_one_hot", true);
                                                                    grid_cfg.use_wall_raycast_8way = get_bool(p_dict, "use_wall_raycast_8_way_normalized", true);
                                                                },
                                                                "Objective-v1" => {
                                                                    obj_cfg.use_relative_pos = get_bool(p_dict, "use_objective_relative_pos_normalized", true);
                                                                    obj_cfg.use_angle_sin_cos = get_bool(p_dict, "use_objective_angle_sin_cos", true);
                                                                    obj_cfg.use_pathfinding = get_bool(p_dict, "use_pathfinding_to_objective_exists", true);
                                                                },
                                                                "SnakeBody-v1" => {
                                                                    body_cfg.use_tail_distance = get_bool(p_dict, "use_tail_distance_normalized", true);
                                                                    body_cfg.use_immediate_danger = get_bool(p_dict, "use_body_awareness_immediate", true);
                                                                    body_cfg.use_length_normalized = get_bool(p_dict, "use_snake_length_normalized", true);
                                                                    body_cfg.use_steps_normalized = get_bool(p_dict, "use_steps_since_food_normalized", true);
                                                                    body_cfg.use_body_raycast_8way = get_bool(p_dict, "use_body_raycast_8_way_normalized", true);
                                                                    body_cfg.use_available_space = get_bool(p_dict, "use_available_space_norm", true);
                                                                    body_cfg.use_path_to_tail = get_bool(p_dict, "use_pathfinding_to_tail_exists", false);
                                                                },
                                                                "MultiAgent-v1" => {
                                                                    multi_cfg.use_opponent_relative_pos = get_bool(p_dict, "use_opponent_relative_pos", true);
                                                                    multi_cfg.use_opponent_direction_one_hot = get_bool(p_dict, "use_opponent_direction_one_hot", true);
                                                                    multi_cfg.use_opponent_head_dist_norm = get_bool(p_dict, "use_opponent_head_dist_norm", true);
                                                                },
                                                                _ => {}
                                                            }
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        let game = SingleSnake::new(config, 42);

        Ok(Self { game, weights, grid_cfg, obj_cfg, body_cfg, multi_cfg })
    }

    pub fn step_and_extract<'py>(
        &mut self,
        py: Python<'py>,
        action: i32,
    ) -> PyResult<(Bound<'py, PyArray1<f32>>, f32, bool, PyObject)> {
        let (features, reward, done, reason) = py.allow_threads(|| {
            let (reward, done, reason) = self.game.step(action);
            let features = self.extract_features();
            (features, reward, done, reason)
        });

        let obs_array = features.into_pyarray_bound(py);

        let info = PyDict::new_bound(py);
        info.set_item("termination_reason", reason)?;
        info.set_item("score", self.game.state.score)?;

        Ok((obs_array, reward, done, info.into()))
    }

    pub fn reset_and_extract<'py>(&mut self, py: Python<'py>, seed: u64) -> PyResult<Bound<'py, PyArray1<f32>>> {
        py.allow_threads(|| {
            self.game.rng = rand::SeedableRng::seed_from_u64(seed);
            self.game.reset_state();
        });
        let features = self.extract_features();
        Ok(features.into_pyarray_bound(py))
    }

    pub fn set_curriculum_start_length(&mut self, length: i32) {
        self.game.set_curriculum_start_length(length);
    }

    pub fn clone_game_state(&self) -> SnakeStateCapsule {
        SnakeStateCapsule(self.game.clone_state())
    }

    pub fn restore_game_state(&mut self, capsule: &SnakeStateCapsule) {
        self.game.restore_state(capsule.0.clone());
    }

    pub fn get_render_state<'py>(&self, py: Python<'py>) -> PyResult<PyObject> {
        let dict = PyDict::new_bound(py);

        let mut body_vec = Vec::new();
        for p in &self.game.state.body {
            body_vec.push((p.x, p.y));
        }

        let snake_dict = PyDict::new_bound(py);
        snake_dict.set_item("body", body_vec)?;
        snake_dict.set_item("score", self.game.state.score)?;
        snake_dict.set_item("alive", self.game.state.alive)?;

        let snakes_list = PyList::empty_bound(py);
        snakes_list.append(snake_dict)?;

        dict.set_item("snakes_data", snakes_list)?;
        dict.set_item("food", (self.game.state.food.x, self.game.state.food.y))?;

        Ok(dict.into())
    }

    fn extract_features(&self) -> Vec<f32> {
        let state = &self.game.state;
        let head = state.body[0];
        let max_steps = (self.game.config.grid_w * self.game.config.grid_h) as f32 * self.game.config.max_steps_food_factor;

        extract_all_scaled(
            head,
            &state.body,
            state.direction,
            state.food,
            state.steps_since_food,
            max_steps,
            None,
            None,
            self.game.config.grid_w,
            self.game.config.grid_h,
            &self.grid_cfg,
            &self.obj_cfg,
            &self.body_cfg,
            &self.multi_cfg,
            &self.weights,
        )
    }
}


#[pyclass(name = "RustSnakeMultiEnv")]
pub struct RustSnakeMultiEnv {
    game: MultiSnake,
    weights: ScalingWeights,
    grid_cfg: CoreGridConfig,
    obj_cfg: ObjectiveConfig,
    body_cfg: SnakeBodyConfig,
    multi_cfg: MultiAgentConfig,
}

#[pymethods]
impl RustSnakeMultiEnv {
    #[new]
    pub fn new(
        env_config: &Bound<'_, PyDict>,
        ruleset_config: &Bound<'_, PyDict>,
        _feature_config: &Bound<'_, PyList>
    ) -> PyResult<Self> {
        let grid_w = get_i32(env_config, "grid_w", 10);
        let grid_h = get_i32(env_config, "grid_h", 10);
        let num_agents = get_i32(env_config, "num_agents", 2) as usize;

        let reward_food = get_f32(ruleset_config, "reward_food", 10.0);
        let reward_death = get_f32(ruleset_config, "reward_death", -10.0);
        let reward_step = get_f32(ruleset_config, "reward_step", 0.0);
        let reward_closer = get_f32(ruleset_config, "reward_closer", 0.1);
        let reward_further = get_f32(ruleset_config, "reward_further", -0.1);
        let max_steps_food_factor = get_f32(ruleset_config, "max_steps_food_factor", 2.5);
        let curriculum_start_length = get_i32(ruleset_config, "curriculum_start_length", 3);
        let reward_win = get_f32(ruleset_config, "reward_win", 10.0);
        let reward_lose = get_f32(ruleset_config, "reward_lose", -10.0);
        let reward_draw = get_f32(ruleset_config, "reward_draw", -0.5);

        let config = SnakeConfig {
            grid_w, grid_h,
            reward_food, reward_death, reward_step,
            reward_closer, reward_further, max_steps_food_factor,
            curriculum_start_length, reward_win, reward_lose, reward_draw
        };

        let mut weights = ScalingWeights { grid_weight: 1.0, body_weight: 1.0, objective_weight: 1.0, multi_weight: 1.0 };
        let mut grid_cfg = CoreGridConfig { use_danger_features: true, use_direction_one_hot: true, use_wall_raycast_8way: true };
        let mut obj_cfg = ObjectiveConfig { use_relative_pos: true, use_angle_sin_cos: true, use_pathfinding: true };
        let mut body_cfg = SnakeBodyConfig { use_tail_distance: true, use_immediate_danger: true, use_length_normalized: true, use_steps_normalized: true, use_body_raycast_8way: true, use_available_space: true, use_path_to_tail: false };
        let mut multi_cfg = MultiAgentConfig { use_opponent_relative_pos: true, use_opponent_direction_one_hot: true, use_opponent_head_dist_norm: true };

        if let Ok(item0) = _feature_config.get_item(0) {
            if let Ok(dict0) = item0.downcast::<PyDict>() {
                if let Ok(Some(params)) = dict0.get_item("params") {
                    if let Ok(params_dict) = params.downcast::<PyDict>() {
                        weights.grid_weight = get_f32(params_dict, "grid_weight", 1.0);
                        weights.body_weight = get_f32(params_dict, "body_weight", 1.0);
                        weights.objective_weight = get_f32(params_dict, "objective_weight", 1.0);
                        weights.multi_weight = get_f32(params_dict, "multi_weight", 1.0);

                        if let Ok(Some(extractors)) = params_dict.get_item("extractors") {
                            if let Ok(ext_list) = extractors.downcast::<PyList>() {
                                for i in 0..ext_list.len() {
                                    if let Ok(ext_item) = ext_list.get_item(i) {
                                        if let Ok(ext_dict) = ext_item.downcast::<PyDict>() {
                                            if let Ok(Some(t)) = ext_dict.get_item("type") {
                                                if let Ok(t_str) = t.extract::<String>() {
                                                    if let Ok(Some(p)) = ext_dict.get_item("params") {
                                                        if let Ok(p_dict) = p.downcast::<PyDict>() {
                                                            match t_str.as_str() {
                                                                "CoreGrid-v1" => {
                                                                    grid_cfg.use_danger_features = get_bool(p_dict, "use_danger_features", true);
                                                                    grid_cfg.use_direction_one_hot = get_bool(p_dict, "use_direction_one_hot", true);
                                                                    grid_cfg.use_wall_raycast_8way = get_bool(p_dict, "use_wall_raycast_8_way_normalized", true);
                                                                },
                                                                "Objective-v1" => {
                                                                    obj_cfg.use_relative_pos = get_bool(p_dict, "use_objective_relative_pos_normalized", true);
                                                                    obj_cfg.use_angle_sin_cos = get_bool(p_dict, "use_objective_angle_sin_cos", true);
                                                                    obj_cfg.use_pathfinding = get_bool(p_dict, "use_pathfinding_to_objective_exists", true);
                                                                },
                                                                "SnakeBody-v1" => {
                                                                    body_cfg.use_tail_distance = get_bool(p_dict, "use_tail_distance_normalized", true);
                                                                    body_cfg.use_immediate_danger = get_bool(p_dict, "use_body_awareness_immediate", true);
                                                                    body_cfg.use_length_normalized = get_bool(p_dict, "use_snake_length_normalized", true);
                                                                    body_cfg.use_steps_normalized = get_bool(p_dict, "use_steps_since_food_normalized", true);
                                                                    body_cfg.use_body_raycast_8way = get_bool(p_dict, "use_body_raycast_8_way_normalized", true);
                                                                    body_cfg.use_available_space = get_bool(p_dict, "use_available_space_norm", true);
                                                                    body_cfg.use_path_to_tail = get_bool(p_dict, "use_pathfinding_to_tail_exists", false);
                                                                },
                                                                "MultiAgent-v1" => {
                                                                    multi_cfg.use_opponent_relative_pos = get_bool(p_dict, "use_opponent_relative_pos", true);
                                                                    multi_cfg.use_opponent_direction_one_hot = get_bool(p_dict, "use_opponent_direction_one_hot", true);
                                                                    multi_cfg.use_opponent_head_dist_norm = get_bool(p_dict, "use_opponent_head_dist_norm", true);
                                                                },
                                                                _ => {}
                                                            }
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        let game = MultiSnake::new(config, num_agents, 42);
        Ok(Self { game, weights, grid_cfg, obj_cfg, body_cfg, multi_cfg })
    }

    pub fn step_and_extract<'py>(
        &mut self,
        py: Python<'py>,
        actions: Vec<i32>,
    ) -> PyResult<(Vec<Bound<'py, PyArray1<f32>>>, Vec<f32>, bool, PyObject)> {
        let (features, rewards, done, reason) = py.allow_threads(|| {
            let (rewards, done, reason) = self.game.step(&actions);
            let features = self.extract_features();
            (features, rewards, done, reason)
        });

        let py_features: Vec<_> = features.into_iter().map(|f| f.into_pyarray_bound(py)).collect();
        let info = PyDict::new_bound(py);
        info.set_item("termination_reason", reason)?;
        info.set_item("winner", if rewards[0] > rewards[1] { 0 } else if rewards[1] > rewards[0] { 1 } else { -1 })?;

        Ok((py_features, rewards, done, info.into()))
    }

    pub fn reset_and_extract<'py>(&mut self, py: Python<'py>, seed: u64) -> PyResult<Vec<Bound<'py, PyArray1<f32>>>> {
        py.allow_threads(|| {
            self.game.rng = rand::SeedableRng::seed_from_u64(seed);
            self.game.reset_state();
        });
        let features = self.extract_features();
        Ok(features.into_iter().map(|f| f.into_pyarray_bound(py)).collect())
    }

    pub fn set_curriculum_start_length(&mut self, length: i32) {
        self.game.set_curriculum_start_length(length);
    }

    pub fn get_render_state<'py>(&self, py: Python<'py>) -> PyResult<PyObject> {
        let dict = PyDict::new_bound(py);
        let snakes_list = PyList::empty_bound(py);

        for snake in &self.game.snakes {
            let snake_dict = PyDict::new_bound(py);
            let mut body_vec = Vec::new();
            for p in &snake.body { body_vec.push((p.x, p.y)); }
            snake_dict.set_item("body", body_vec)?;
            snake_dict.set_item("score", snake.score)?;
            snake_dict.set_item("alive", snake.alive)?;
            snakes_list.append(snake_dict)?;
        }

        dict.set_item("snakes_data", snakes_list)?;
        dict.set_item("food", (self.game.food.x, self.game.food.y))?;
        Ok(dict.into())
    }

    fn extract_features(&self) -> Vec<Vec<f32>> {
        let mut all_features = Vec::new();
        let max_steps = (self.game.config.grid_w * self.game.config.grid_h) as f32 * self.game.config.max_steps_food_factor;

        for i in 0..self.game.n_agents {
            let state = &self.game.snakes[i];
            let head = if state.body.is_empty() { crate::snake::Point::new(-1, -1) } else { state.body[0] };
            let opp_idx = 1 - i;
            let opponent_body = if self.game.snakes[opp_idx].alive { Some(&self.game.snakes[opp_idx].body) } else { None };
            let opponent_direction = if self.game.snakes[opp_idx].alive { Some(self.game.snakes[opp_idx].direction) } else { None };

            let feats = crate::features::extract_all_scaled(
                head,
                &state.body,
                state.direction,
                self.game.food,
                state.steps_since_food,
                max_steps,
                opponent_body,
                opponent_direction,
                self.game.config.grid_w,
                self.game.config.grid_h,
                &self.grid_cfg,
                &self.obj_cfg,
                &self.body_cfg,
                &self.multi_cfg,
                &self.weights,
            );
            all_features.push(feats);
        }
        all_features
    }
}

pub fn register_module(_py: Python, m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<RustSnakeSingleEnv>()?;
    m.add_class::<SnakeStateCapsule>()?;
    m.add_class::<RustSnakeMultiEnv>()?;
    Ok(())
}
