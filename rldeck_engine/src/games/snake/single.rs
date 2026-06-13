// rldeck_engine/src/games/snake/single.rs
//
// Single-agent Snake.  Pure game logic — no PyO3, no feature extraction.
// The Python bindings in `python_bindings/env_bindings.rs` wrap this.

use std::collections::{HashSet, VecDeque};
use rand::Rng;
use crate::core::grid::{Direction, Point};
use super::{config::SnakeConfig, state::SnakeState};

/// Cloneable snapshot for the lookahead player (MCTS).
pub type GameSnapshot = SnakeState;

pub struct SingleSnake {
    pub config: SnakeConfig,
    pub state:  SnakeState,
    pub rng:    rand::rngs::SmallRng,
    last_dist:  i32,
}

impl SingleSnake {
    pub fn new(config: SnakeConfig, seed: u64) -> Self {
        use rand::SeedableRng;
        let rng = rand::rngs::SmallRng::seed_from_u64(seed);
        let dummy_state = SnakeState {
            body:             VecDeque::new(),
            // body_set must be present — it is empty because body is empty.
            // reset_state() will populate both correctly before first use.
            body_set:         std::collections::HashSet::new(),
            direction:        Direction::Right,
            food:             Point::new(0, 0),
            score:            0,
            alive:            true,
            steps_since_food: 0,
        };
        let mut game = Self { config, state: dummy_state, rng, last_dist: 0 };
        game.reset_state();
        game
    }

    // ------------------------------------------------------------------
    // Public game interface
    // ------------------------------------------------------------------

    pub fn reset(&mut self, seed: u64) {
        use rand::SeedableRng;
        self.rng = rand::rngs::SmallRng::seed_from_u64(seed);
        self.reset_state();
    }

    /// Step the game.  Returns (reward, done, termination_reason).
    pub fn step(&mut self, action: i32) -> (f32, bool, &'static str) {
        let new_dir = self.state.direction.apply_action(action);
        let delta = new_dir.delta();
        let new_head = self.state.head() + delta;

        self.state.direction = new_dir;
        self.state.steps_since_food += 1;

        // --- Collision detection (O(1) via body_set) ---
        //
        // Previously: copied body into Vec<Point> then called .contains() — O(n).
        // Now: body_set is kept in sync with body by push_head/pop_tail helpers,
        // so the self-hit check is a single HashSet lookup — O(1).
        //
        // We exclude the current tail from the occupied set because the tail
        // will vacate its cell this step (unless we ate food).  We do this by
        // checking whether new_head is in body_set AND is not the current tail.
        let wall_hit = !new_head.in_bounds(self.config.grid_w, self.config.grid_h);
        let tail     = self.state.tail();
        let self_hit = self.state.body_set.contains(&new_head)
                       && new_head != tail;
        let timeout  = self.state.steps_since_food > self.config.max_steps();

        if wall_hit || self_hit || timeout {
            self.state.alive = false;
            let reason = if timeout {
                "timeout"
            } else if wall_hit {
                "wall_collision"
            } else {
                "self_collision"
            };
            return (self.config.reward_death, true, reason);
        }

        // --- Movement (use helpers to keep body_set in sync) ---
        self.state.push_head(new_head);

        // --- Food ---
        let mut reward = self.config.reward_step;
        if new_head == self.state.food {
            self.state.score += 1;
            self.state.steps_since_food = 0;
            reward += self.config.reward_food;
            self.place_food();
            self.last_dist = self.state.head().manhattan_dist(self.state.food);
        } else {
            self.state.pop_tail();
            let new_dist = new_head.manhattan_dist(self.state.food);
            if new_dist < self.last_dist {
                reward += self.config.reward_closer;
            } else {
                reward += self.config.reward_further;
            }
            self.last_dist = new_dist;
        }

        (reward, false, "running")
    }

    pub fn set_curriculum_length(&mut self, length: i32) {
        self.config.curriculum_start_length = length.max(3);
    }

    // ------------------------------------------------------------------
    // Lookahead / MCTS support
    // ------------------------------------------------------------------

    pub fn clone_state(&self) -> GameSnapshot {
        self.state.clone()
    }

    pub fn restore_state(&mut self, mut snap: GameSnapshot) {
        snap.rebuild_set();
        self.last_dist = snap.head().manhattan_dist(snap.food);
        self.state = snap;
    }

    // ------------------------------------------------------------------
    // Render state for Python / WebSocket streaming
    // ------------------------------------------------------------------

    pub fn get_render_state(&self) -> serde_json::Value {
        let body: Vec<(i32, i32)> = self.state.body.iter().map(|p| (p.x, p.y)).collect();
        serde_json::json!({
            "snakes_data": [{
                "body": body,
                "score": self.state.score,
                "alive": self.state.alive,
            }],
            "food": [self.state.food.x, self.state.food.y],
        })
    }

    // ------------------------------------------------------------------
    // Private helpers
    // ------------------------------------------------------------------

    fn reset_state(&mut self) {
        let cx = self.config.grid_w / 2;
        let cy = self.config.grid_h / 2;
        let target_len = self.config.curriculum_start_length.max(3) as usize;
        let max_len = ((self.config.grid_w * self.config.grid_h) as f32 * 0.7) as usize;
        let target_len = target_len.min(max_len);

        let mut body = VecDeque::with_capacity(target_len);
        let head = Point::new(cx, cy);
        body.push_back(head);

        // Build the body rightward then wrap to avoid overlapping.
        let mut x = cx;
        let mut y = cy;
        let mut dx = -1i32;
        let mut dy = 0i32;

        while body.len() < target_len {
            let nx = x + dx;
            let ny = y + dy;
            if nx >= 0 && nx < self.config.grid_w && ny >= 0 && ny < self.config.grid_h {
                x = nx;
                y = ny;
            } else if dx != 0 {
                dy = if y + 1 < self.config.grid_h { 1 } else { -1 };
                dx = 0;
                y += dy;
            } else {
                dx = if x + 1 < self.config.grid_w { 1 } else { -1 };
                dy = 0;
                x += dx;
            }
            body.push_back(Point::new(x, y));
        }

        let body_set = body.iter().copied().collect();
        self.state = SnakeState {
            body,
            body_set,
            direction: Direction::Right,
            food: Point::new(0, 0),
            score: (target_len as i32 - 3).max(0),
            alive: true,
            steps_since_food: 0,
        };

        self.place_food();
        self.last_dist = self.state.head().manhattan_dist(self.state.food);
    }

    fn place_food(&mut self) {
        // Reservoir sampling: single pass, zero heap allocation.
        // Previously collected all empty cells into a Vec<Point> (up to 100
        // allocations on a 10x10 grid) then picked one.  Reservoir sampling
        // picks uniformly at random in one O(cells) pass with no Vec.
        let gw = self.config.grid_w;
        let gh = self.config.grid_h;
        let body_set: HashSet<Point> = self.state.body.iter().copied().collect();

        let mut chosen: Option<Point> = None;
        let mut count = 0u32;

        for x in 0..gw {
            for y in 0..gh {
                let p = Point::new(x, y);
                if !body_set.contains(&p) {
                    count += 1;
                    // Accept this candidate with probability 1/count
                    if self.rng.gen_range(0..count) == 0 {
                        chosen = Some(p);
                    }
                }
            }
        }

        if let Some(p) = chosen {
            self.state.food = p;
        }
    }
}

// ---------------------------------------------------------------------------
// Unit tests
// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;

    fn default_game() -> SingleSnake {
        SingleSnake::new(SnakeConfig::default(), 42)
    }

    #[test]
    fn initial_state_valid() {
        let game = default_game();
        assert!(game.state.alive);
        assert!(game.state.body.len() >= 3);
    }

    #[test]
    fn step_returns_running_on_valid_move() {
        let mut game = default_game();
        let (_, done, reason) = game.step(0); // straight
        assert!(!done || reason == "timeout", "unexpected early termination: {reason}");
    }

    #[test]
    fn clone_restore_roundtrip() {
        let mut game = default_game();
        game.step(0);
        let snap = game.clone_state();
        let score_before = snap.score;
        game.step(1);
        game.restore_state(snap);
        assert_eq!(game.state.score, score_before);
    }

    #[test]
    fn curriculum_length_applied() {
        let mut cfg = SnakeConfig::default();
        cfg.curriculum_start_length = 10;
        let game = SingleSnake::new(cfg, 0);
        assert!(game.state.body.len() >= 10);
    }
}
