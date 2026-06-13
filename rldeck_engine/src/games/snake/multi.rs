// rldeck_engine/src/games/snake/multi.rs
//
// Multi-agent (2-player) Snake.
// Pure game logic — the Python bindings wrap this.

use std::collections::{HashSet, VecDeque};
use rand::Rng;
use crate::core::grid::{Direction, Point};
use super::{config::SnakeConfig, state::SnakeState};

const SNAKE_0_WINS: i32 = 0;
const SNAKE_1_WINS: i32 = 1;
const DRAW: i32 = 2;
const NO_WINNER: i32 = -1;

pub struct MultiSnake {
    pub config:   SnakeConfig,
    pub snakes:   Vec<SnakeState>,
    pub food:     Point,
    pub rng:      rand::rngs::SmallRng,
    pub n_agents: usize,
}

impl MultiSnake {
    pub fn new(config: SnakeConfig, n_agents: usize, seed: u64) -> Self {
        use rand::SeedableRng;
        let mut game = Self {
            config,
            snakes: Vec::with_capacity(n_agents),
            food: Point::new(0, 0),
            rng: rand::rngs::SmallRng::seed_from_u64(seed),
            n_agents,
        };
        game.reset_state();
        game
    }

    // ------------------------------------------------------------------
    // Public interface
    // ------------------------------------------------------------------

    pub fn reset(&mut self, seed: u64) {
        use rand::SeedableRng;
        self.rng = rand::rngs::SmallRng::seed_from_u64(seed);
        self.reset_state();
    }

    /// Step both agents simultaneously.
    /// Returns (rewards_vec, done, reason).
    pub fn step(&mut self, actions: &[i32]) -> (Vec<f32>, bool, &'static str) {
        let mut rewards = vec![self.config.reward_step; self.n_agents];
        let alive_before: Vec<bool> = self.snakes.iter().map(|s| s.alive).collect();

        // --- Move all living snakes ---
        for (i, snake) in self.snakes.iter_mut().enumerate() {
            if !snake.alive {
                rewards[i] = 0.0;
                continue;
            }
            let new_dir  = snake.direction.apply_action(actions[i]);
            let new_head = snake.head() + new_dir.delta();
            snake.direction = new_dir;
            // push_head keeps body_set in sync automatically
            snake.push_head(new_head);
            snake.steps_since_food += 1;
        }

        // --- Food collection ---
        let mut ate_food = false;
        for (i, snake) in self.snakes.iter_mut().enumerate() {
            if !snake.alive {
                continue;
            }
            if snake.head() == self.food {
                ate_food = true;
                snake.score += 1;
                snake.steps_since_food = 0;
                rewards[i] += self.config.reward_food;
                // When food is eaten the tail stays — no pop needed.
                // body_set remains correct.
            } else {
                // pop_tail keeps body_set in sync automatically
                snake.pop_tail();
            }
        }
        if ate_food {
            self.place_food();
        }

        // --- Collision resolution ---
        let (_winner, reason) = self.resolve_collisions(&alive_before, &mut rewards);

        let done = self.snakes.iter().all(|s| !s.alive);
        (rewards, done, reason)
    }

    pub fn set_curriculum_length(&mut self, length: i32) {
        self.config.curriculum_start_length = length.max(3);
    }

    pub fn get_render_state(&self) -> serde_json::Value {
        let snakes: Vec<_> = self
            .snakes
            .iter()
            .map(|s| {
                let body: Vec<(i32, i32)> = s.body.iter().map(|p| (p.x, p.y)).collect();
                serde_json::json!({
                    "body":  body,
                    "score": s.score,
                    "alive": s.alive,
                })
            })
            .collect();

        serde_json::json!({
            "snakes_data": snakes,
            "food": [self.food.x, self.food.y],
        })
    }

    // ------------------------------------------------------------------
    // Private helpers
    // ------------------------------------------------------------------

    fn reset_state(&mut self) {
        let gw = self.config.grid_w;
        let gh = self.config.grid_h;
        let target_len = self.config.curriculum_start_length.max(3) as usize;

        let starts: Vec<(i32, i32, Direction)> = vec![
            (gw / 4,     gh / 2,     Direction::Right),
            (3 * gw / 4, gh / 2 + 1, Direction::Left),
        ];

        self.snakes.clear();
        for (idx, (sx, sy, dir)) in starts.iter().enumerate() {
            if idx >= self.n_agents {
                break;
            }
            let head = Point::new(*sx, *sy);
            let mut body = VecDeque::with_capacity(target_len);
            body.push_back(head);

            // Extend body away from the start direction
            let (mut dx, mut dy) = match dir {
                Direction::Right => (-1, 0),
                Direction::Left  => ( 1, 0),
                Direction::Up    => ( 0, 1),
                Direction::Down  => ( 0,-1),
            };
            let mut x = head.x;
            let mut y = head.y;

            while body.len() < target_len {
                let nx = x + dx;
                let ny = y + dy;
                if nx >= 0 && nx < gw && ny >= 0 && ny < gh {
                    x = nx; y = ny;
                } else {
                    if dx != 0 { dy = if y+1 < gh { 1 } else { -1 }; dx = 0; }
                    else       { dx = if x+1 < gw { 1 } else { -1 }; dy = 0; }
                    x += dx; y += dy;
                }
                body.push_back(Point::new(x, y));
            }

            let body_set = body.iter().copied().collect();
            self.snakes.push(SnakeState {
                body,
                body_set,
                direction: *dir,
                food:  Point::new(0, 0), // unused — food is global
                score: 0,
                alive: true,
                steps_since_food: 0,
            });
        }
        self.place_food();
    }

    fn place_food(&mut self) {
        // Reservoir sampling — same fix as single.rs.
        // Eliminates the Vec<Point> allocation on every food placement.
        let gw = self.config.grid_w;
        let gh = self.config.grid_h;
        let mut occupied = HashSet::new();
        for s in &self.snakes {
            if s.alive {
                occupied.extend(s.body.iter().copied());
            }
        }

        let mut chosen: Option<Point> = None;
        let mut count = 0u32;

        for x in 0..gw {
            for y in 0..gh {
                let p = Point::new(x, y);
                if !occupied.contains(&p) {
                    count += 1;
                    if self.rng.gen_range(0..count) == 0 {
                        chosen = Some(p);
                    }
                }
            }
        }

        if let Some(p) = chosen {
            self.food = p;
        }
    }

    fn is_collision(&self, pt: Point, agent_idx: usize) -> bool {
        if !pt.in_bounds(self.config.grid_w, self.config.grid_h) {
            return true;
        }
        // Self collision (skip head = index 0)
        for seg in self.snakes[agent_idx].body.iter().skip(1) {
            if *seg == pt {
                return true;
            }
        }
        // Opponent collision
        let opp = 1 - agent_idx;
        if self.snakes[opp].alive {
            for seg in self.snakes[opp].body.iter() {
                if *seg == pt {
                    return true;
                }
            }
        }
        false
    }

    fn resolve_collisions(
        &mut self,
        alive_before: &[bool],
        rewards: &mut Vec<f32>,
    ) -> (i32, &'static str) {
        let max_steps = self.config.max_steps();

        if self.n_agents < 2 {
            return (NO_WINNER, "running");
        }

        let h0 = self.snakes[0].head();
        let h1 = self.snakes[1].head();

        let mut winner = NO_WINNER;
        let mut reason = "running";

        // Head-on collision
        if h0 == h1 && alive_before[0] && alive_before[1] {
            self.snakes[0].alive = false;
            self.snakes[1].alive = false;
            winner = DRAW;
            reason = "head_on_collision";
        } else {
            if alive_before[0] && self.is_collision(h0, 0) {
                self.snakes[0].alive = false;
            }
            if alive_before[1] && self.is_collision(h1, 1) {
                self.snakes[1].alive = false;
            }

            if !self.snakes[0].alive && !self.snakes[1].alive {
                winner = DRAW;
                reason = "mutual_collision";
            } else if !self.snakes[0].alive && alive_before[0] {
                winner = SNAKE_1_WINS;
                reason = "p1_collided";
            } else if !self.snakes[1].alive && alive_before[1] {
                winner = SNAKE_0_WINS;
                reason = "p2_collided";
            }
        }

        // Timeout
        if winner == NO_WINNER {
            let t0 = alive_before[0] && self.snakes[0].steps_since_food > max_steps;
            let t1 = alive_before[1] && self.snakes[1].steps_since_food > max_steps;
            if t0 && t1 {
                winner = DRAW; reason = "mutual_timeout";
                self.snakes[0].alive = false; self.snakes[1].alive = false;
            } else if t0 {
                winner = SNAKE_1_WINS; reason = "p1_timeout";
                self.snakes[0].alive = false;
            } else if t1 {
                winner = SNAKE_0_WINS; reason = "p2_timeout";
                self.snakes[1].alive = false;
            }
        }

        // Apply terminal rewards
        for i in 0..self.n_agents {
            if alive_before[i] && !self.snakes[i].alive {
                rewards[i] += self.config.reward_death;
                match winner {
                    w if w == i as i32       => rewards[i] += self.config.reward_win,
                    w if w == (1-i) as i32   => rewards[i] += self.config.reward_lose,
                    w if w == DRAW           => rewards[i] += self.config.reward_draw,
                    _                        => {}
                }
            }
        }

        (winner, reason)
    }
}
