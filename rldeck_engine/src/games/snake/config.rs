// rldeck_engine/src/games/snake/config.rs
//
// All knobs for the Snake game in one struct.
// Constructed from the Python ruleset_params dict in the PyO3 bindings.

/// Complete configuration for a Snake game instance.
#[derive(Debug, Clone)]
pub struct SnakeConfig {
    // Grid
    pub grid_w: i32,
    pub grid_h: i32,

    // Rewards
    pub reward_food:           f32,
    pub reward_death:          f32,
    pub reward_step:           f32,
    pub reward_closer:         f32,
    pub reward_further:        f32,
    pub max_steps_food_factor: f32,
    pub curriculum_start_length: i32,

    // MARL-only
    pub reward_win:  f32,
    pub reward_lose: f32,
    pub reward_draw: f32,
}

impl Default for SnakeConfig {
    fn default() -> Self {
        Self {
            grid_w: 10,
            grid_h: 10,
            reward_food:             10.0,
            reward_death:           -10.0,
            reward_step:             0.0,
            reward_closer:           0.1,
            reward_further:         -0.1,
            max_steps_food_factor:   2.5,
            curriculum_start_length: 3,
            reward_win:              1.0,
            reward_lose:            -1.0,
            reward_draw:            -0.5,
        }
    }
}

impl SnakeConfig {
    /// Maximum steps before timeout for a single-agent episode.
    #[inline]
    pub fn max_steps(&self) -> i32 {
        ((self.grid_w * self.grid_h) as f32 * self.max_steps_food_factor) as i32
    }
}
