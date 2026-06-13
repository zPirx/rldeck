// rldeck_engine/src/games/mod.rs
//
// The `Game` trait is the single contract every new game must implement.
// Adding Tron, Pacman, etc. means writing a struct that impls this trait
// — the VecEnv infrastructure, feature extraction pipeline, and Python
// bindings all work automatically.

pub mod snake;

// ---------------------------------------------------------------------------
// Shared reward config (every grid game uses the same knobs)
// ---------------------------------------------------------------------------

/// Reward parameters shared by all single-agent grid games.
/// Extra game-specific fields are added in each game's own config struct.
#[derive(Debug, Clone)]
pub struct BaseRewardConfig {
    pub reward_food:             f32,
    pub reward_death:            f32,
    pub reward_step:             f32,
    pub reward_closer:           f32,
    pub reward_further:          f32,
    pub max_steps_food_factor:   f32,
    pub curriculum_start_length: i32,
}

impl Default for BaseRewardConfig {
    fn default() -> Self {
        Self {
            reward_food:             10.0,
            reward_death:           -10.0,
            reward_step:             0.0,
            reward_closer:           0.1,
            reward_further:         -0.1,
            max_steps_food_factor:   2.5,
            curriculum_start_length: 3,
        }
    }
}

/// Multi-agent reward parameters (e.g. MARL Snake).
#[derive(Debug, Clone)]
pub struct MarlRewardConfig {
    pub base:         BaseRewardConfig,
    pub reward_win:   f32,
    pub reward_lose:  f32,
    pub reward_draw:  f32,
}

impl Default for MarlRewardConfig {
    fn default() -> Self {
        Self {
            base:        BaseRewardConfig::default(),
            reward_win:  10.0,
            reward_lose: -10.0,
            reward_draw: -0.5,
        }
    }
}

// ---------------------------------------------------------------------------
// The Game trait
// ---------------------------------------------------------------------------

/// Every game environment must implement this trait.
///
/// The trait is intentionally minimal.  Heavy feature extraction lives in
/// `src/features/` and is wired in separately.  This keeps the game logic
/// clean and makes it easy to swap feature sets without changing game code.
pub trait Game: Send + Sync {
    /// Reset to a fresh episode, seeded with `seed`.
    /// Returns the raw game state (which the feature extractor will consume).
    fn reset(&mut self, seed: u64);

    /// Step the game forward with the given action(s).
    /// Returns `(reward, done, termination_reason)`.
    fn step(&mut self, action: i32) -> (f32, bool, &'static str);

    /// Grid width.
    fn grid_w(&self) -> i32;

    /// Grid height.
    fn grid_h(&self) -> i32;

    /// Number of discrete actions available.
    fn action_size(&self) -> usize;

    /// Total observation dimensionality (flat feature vector length).
    fn obs_size(&self) -> usize;

    /// Snake-specific: update the curriculum difficulty before the next reset.
    fn set_curriculum_length(&mut self, _length: i32) {}

    /// Human-readable name for the game (used in logs / REST API).
    fn name(&self) -> &'static str;
}

// ---------------------------------------------------------------------------
// Step result — used by VecEnv machinery
// ---------------------------------------------------------------------------

/// Outcome of one game step, generic enough for any game.
pub struct StepResult {
    pub reward: f32,
    pub done: bool,
    pub reason: &'static str,
    /// Optional scalar "score" (e.g. food eaten) for the metrics pipeline.
    pub score: i32,
}
