// rldeck_engine/src/features/mod.rs
//
// Feature extraction lives here.  Each extractor is a plain function or
// struct that takes a game state reference and appends f32 values to a Vec.
// This keeps feature code completely decoupled from game logic.

use std::collections::{HashSet, VecDeque};
use crate::core::{
    bfs::{bfs_available_space, bfs_path_exists, body_raycast_8, wall_raycast_8},
    grid::{Direction, Point},
};
use crate::games::snake::state::SnakeState;

// ---------------------------------------------------------------------------
// Feature configuration mirrors the Python extractor YAML params.
// All booleans default to true to match the existing Python defaults.
// ---------------------------------------------------------------------------

#[derive(Debug, Clone)]
pub struct CoreGridConfig {
    pub use_danger_features:          bool,
    pub use_direction_one_hot:        bool,
    pub use_wall_raycast_8way:        bool,
}

impl Default for CoreGridConfig {
    fn default() -> Self {
        // ALL flags default to false to match Python extractor behaviour.
        // In Python, any flag not listed in the YAML params block is False.
        // Rust must behave identically so that params: {} produces the same
        // feature vector regardless of which extractor runs the env.
        //
        // To enable a feature, list it explicitly in the YAML:
        //   - type: "CoreGrid-v1"
        //     params:
        //       use_wall_raycast_8_way_normalized: true
        Self {
            use_danger_features:          false,
            use_direction_one_hot:        false,
            use_wall_raycast_8way:        false,
        }
    }
}

#[derive(Debug, Clone)]
pub struct ObjectiveConfig {
    pub use_relative_pos:             bool,
    pub use_angle_sin_cos:            bool,
    pub use_pathfinding:              bool,
}

impl Default for ObjectiveConfig {
    fn default() -> Self {
        // All false — must be explicitly enabled in YAML, matching Python.
        Self {
            use_relative_pos:  false,
            use_angle_sin_cos: false,
            use_pathfinding:   false,
        }
    }
}

#[derive(Debug, Clone)]
pub struct SnakeBodyConfig {
    pub use_tail_distance:            bool,
    pub use_body_awareness_immediate: bool,
    pub use_length_normalized:        bool,
    pub use_steps_normalized:         bool,
    pub use_body_raycast_8way:        bool,
    pub use_available_space:          bool,
    pub use_path_to_tail:             bool,
}

impl Default for SnakeBodyConfig {
    fn default() -> Self {
        // All false — must be explicitly enabled in YAML, matching Python.
        // Note: use_path_to_tail was already false — kept consistent.
        Self {
            use_tail_distance:            false,
            use_body_awareness_immediate: false,
            use_length_normalized:        false,
            use_steps_normalized:         false,
            use_body_raycast_8way:        false,
            use_available_space:          false,
            use_path_to_tail:             false,
        }
    }
}

#[derive(Debug, Clone)]
pub struct MultiAgentConfig {
    pub use_opponent_relative_pos:         bool,
    pub use_opponent_direction_one_hot:    bool,
    pub use_opponent_head_dist_norm:       bool,
}

impl Default for MultiAgentConfig {
    fn default() -> Self {
        // All false — must be explicitly enabled in YAML, matching Python.
        Self {
            use_opponent_relative_pos:         false,
            use_opponent_direction_one_hot:    false,
            use_opponent_head_dist_norm:       false,
        }
    }
}

/// Per-group importance weights for the FeatureScalingWrapper equivalent.
#[derive(Debug, Clone)]
pub struct ScalingWeights {
    pub grid:      f32,
    pub objective: f32,
    pub body:      f32,
    pub multi:     f32,
}

impl Default for ScalingWeights {
    fn default() -> Self {
        Self { grid: 1.0, objective: 1.0, body: 1.0, multi: 1.0 }
    }
}

// ---------------------------------------------------------------------------
// Individual extractors
// ---------------------------------------------------------------------------

/// Extracts CoreGrid-v1 features and appends them to `out`.
pub fn extract_core_grid(
    head:     Point,
    dir:      Direction,
    body:     &VecDeque<Point>,
    opp_body: Option<&VecDeque<Point>>,
    gw: i32, gh: i32,
    cfg: &CoreGridConfig,
    out: &mut Vec<f32>,
) {
    let mut obstacles: HashSet<Point> = body.iter().skip(1).copied().collect();
    if let Some(ob) = opp_body {
        obstacles.extend(ob.iter().copied());
    }

    if cfg.use_danger_features {
        let straight = head + dir.delta();
        let right    = head + dir.turn_right().delta();
        let left     = head + dir.turn_left().delta();
        for pt in [straight, right, left] {
            let danger = obstacles.contains(&pt) || !pt.in_bounds(gw, gh);
            out.push(if danger { 1.0 } else { 0.0 });
        }
    }

    if cfg.use_direction_one_hot {
        let one_hot = match dir {
            Direction::Up    => [1.0, 0.0, 0.0, 0.0],
            Direction::Down  => [0.0, 1.0, 0.0, 0.0],
            Direction::Left  => [0.0, 0.0, 1.0, 0.0],
            Direction::Right => [0.0, 0.0, 0.0, 1.0],
        };
        out.extend_from_slice(&one_hot);
    }

    if cfg.use_wall_raycast_8way {
        let rays = wall_raycast_8(head, gw, gh);
        out.extend_from_slice(&rays);
    }
}

/// Extracts Objective-v1 features.
pub fn extract_objective(
    head:     Point,
    food:     Point,
    occupied: &HashSet<Point>,
    gw: i32, gh: i32,
    cfg: &ObjectiveConfig,
    out: &mut Vec<f32>,
) {
    if cfg.use_relative_pos {
        out.push((food.x - head.x) as f32 / gw as f32);
        out.push((food.y - head.y) as f32 / gh as f32);
    }
    if cfg.use_angle_sin_cos {
        let angle = ((food.y - head.y) as f32).atan2((food.x - head.x) as f32);
        out.push(angle.sin());
        out.push(angle.cos());
    }
    if cfg.use_pathfinding {
        let exists = bfs_path_exists(head, food, occupied, gw, gh);
        out.push(if exists { 1.0 } else { 0.0 });
    }
}

/// Extracts SnakeBody-v1 features.
pub fn extract_snake_body(
    head:             Point,
    body:             &VecDeque<Point>,
    dir:              Direction,
    opp_body:         Option<&VecDeque<Point>>,
    steps_since_food: i32,
    max_steps:        f32,
    gw: i32, gh: i32,
    cfg: &SnakeBodyConfig,
    out: &mut Vec<f32>,
) {
    let tail = *body.back().unwrap_or(&head);
    let body_set: HashSet<Point> = body.iter().skip(1).copied().collect();
    let mut all_obstacles = body_set.clone();
    if let Some(ob) = opp_body {
        all_obstacles.extend(ob.iter().copied());
    }

    if cfg.use_tail_distance {
        out.push(head.manhattan_dist(tail) as f32 / (gw + gh) as f32);
    }
    if cfg.use_body_awareness_immediate {
        for action_delta in [dir.delta(), dir.turn_right().delta(), dir.turn_left().delta()] {
            let pt = head + action_delta;
            out.push(if body_set.contains(&pt) { 1.0 } else { 0.0 });
        }
    }
    if cfg.use_length_normalized {
        out.push(body.len() as f32 / (gw * gh) as f32);
    }
    if cfg.use_steps_normalized {
        out.push(steps_since_food as f32 / max_steps);
    }
    if cfg.use_body_raycast_8way {
        let rays = body_raycast_8(head, &body_set, gw, gh);
        out.extend_from_slice(&rays);
    }
    if cfg.use_available_space {
        let total_area = (gw * gh) as f32;
        let mut obs_no_tail = all_obstacles.clone();
        obs_no_tail.remove(&tail);
        for delta in [dir.delta(), dir.turn_right().delta(), dir.turn_left().delta()] {
            let next = head + delta;
            let space = bfs_available_space(next, &obs_no_tail, gw, gh);
            out.push(space as f32 / total_area);
        }
    }
    if cfg.use_path_to_tail {
        let mut obs_no_tail = all_obstacles.clone();
        obs_no_tail.remove(&tail);
        let exists = bfs_path_exists(head, tail, &obs_no_tail, gw, gh);
        out.push(if exists { 1.0 } else { 0.0 });
    }
}

/// Extracts MultiAgent-v1 features.
pub fn extract_multi_agent(
    head:      Point,
    opp_head:  Option<Point>,
    opp_dir:   Option<Direction>,
    gw: i32, gh: i32,
    cfg: &MultiAgentConfig,
    out: &mut Vec<f32>,
) {
    let feature_count = cfg.use_opponent_relative_pos as usize * 2
        + cfg.use_opponent_direction_one_hot as usize * 4
        + cfg.use_opponent_head_dist_norm as usize;

    if let Some(oh) = opp_head {
        if cfg.use_opponent_relative_pos {
            out.push((oh.x - head.x) as f32 / gw as f32);
            out.push((oh.y - head.y) as f32 / gh as f32);
        }
        if cfg.use_opponent_direction_one_hot {
            let one_hot = match opp_dir {
                Some(Direction::Up)    => [1.0, 0.0, 0.0, 0.0],
                Some(Direction::Down)  => [0.0, 1.0, 0.0, 0.0],
                Some(Direction::Left)  => [0.0, 0.0, 1.0, 0.0],
                Some(Direction::Right) => [0.0, 0.0, 0.0, 1.0],
                None                   => [0.0, 0.0, 0.0, 0.0],
            };
            out.extend_from_slice(&one_hot);
        }
        if cfg.use_opponent_head_dist_norm {
            out.push(head.manhattan_dist(oh) as f32 / (gw + gh) as f32);
        }
    } else {
        // Opponent is dead — output zeros
        for _ in 0..feature_count {
            out.push(0.0);
        }
    }
}

// ---------------------------------------------------------------------------
// Composite extractor — combines all four blocks with scaling
// ---------------------------------------------------------------------------

/// Extract the complete feature vector for one agent with per-group weights.
/// This is the primary entry point called from the Python bindings.
#[allow(clippy::too_many_arguments)]
pub fn extract_all(
    state:    &SnakeState,
    food:     Point,
    opp:      Option<(&VecDeque<Point>, Direction)>,
    gw: i32, gh: i32,
    max_steps: f32,
    grid_cfg:  &CoreGridConfig,
    obj_cfg:   &ObjectiveConfig,
    body_cfg:  &SnakeBodyConfig,
    multi_cfg: &MultiAgentConfig,
    weights:   &ScalingWeights,
) -> Vec<f32> {
    let mut buf = Vec::with_capacity(64);

    let head = state.head();
    let dir  = state.direction;
    let opp_body = opp.map(|(b, _)| b);
    let opp_dir  = opp.map(|(_, d)| d);

    let start = buf.len();
    extract_core_grid(head, dir, &state.body, opp_body, gw, gh, grid_cfg, &mut buf);
    apply_weight(&mut buf, start, weights.grid);

    let body_set: HashSet<Point> = state.body.iter().skip(1).copied().collect();
    let mut occupied = body_set.clone();
    if let Some(ob) = opp_body { occupied.extend(ob.iter().copied()); }

    let start = buf.len();
    extract_objective(head, food, &occupied, gw, gh, obj_cfg, &mut buf);
    apply_weight(&mut buf, start, weights.objective);

    let start = buf.len();
    extract_snake_body(head, &state.body, dir, opp_body,
                       state.steps_since_food, max_steps, gw, gh, body_cfg, &mut buf);
    apply_weight(&mut buf, start, weights.body);

    let opp_head = opp_body.and_then(|b| b.front().copied());
    let start = buf.len();
    extract_multi_agent(head, opp_head, opp_dir, gw, gh, multi_cfg, &mut buf);
    apply_weight(&mut buf, start, weights.multi);

    buf
}

#[inline]
fn apply_weight(buf: &mut Vec<f32>, from: usize, w: f32) {
    if (w - 1.0).abs() > 1e-6 {
        for v in &mut buf[from..] {
            *v *= w;
        }
    }
}

// ---------------------------------------------------------------------------
// Unit tests
// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn core_grid_output_size_default() {
        let head = Point::new(5, 5);
        let dir  = Direction::Right;
        let body: VecDeque<Point> = [Point::new(5, 5), Point::new(4, 5)].iter().copied().collect();
        let mut out = Vec::new();
        extract_core_grid(head, dir, &body, None, 10, 10, &CoreGridConfig::default(), &mut out);
        // 3 danger + 4 direction + 8 wall raycasts = 15
        assert_eq!(out.len(), 15);
    }

    #[test]
    fn objective_output_size_default() {
        let mut out = Vec::new();
        let occupied = HashSet::new();
        extract_objective(
            Point::new(0, 0), Point::new(5, 5),
            &occupied, 10, 10,
            &ObjectiveConfig::default(), &mut out,
        );
        // 2 relative + 2 angle + 1 path = 5
        assert_eq!(out.len(), 5);
    }
}
