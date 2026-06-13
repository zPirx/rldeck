// rldeck_engine/src/games/snake/state.rs
//
// The full mutable state of one snake.  Kept in its own file so that
// the lookahead player and MCTS can clone/restore states cheaply.

use std::collections::{HashSet, VecDeque};
use crate::core::grid::{Direction, Point};

/// The complete mutable state of a single snake agent.
///
/// `body_set` mirrors `body` as a HashSet for O(1) collision detection.
/// Previously `single.rs` copied body into a Vec and did a linear scan
/// on every step — O(n) at length 50+ was measurable at high step rates.
///
/// Invariant: `body_set` must always equal `body.iter().copied().collect()`.
/// Use `push_head` / `pop_tail` helpers to maintain this automatically.
#[derive(Debug, Clone)]
pub struct SnakeState {
    pub body:             VecDeque<Point>,
    /// Kept in sync with `body` for O(1) collision lookups.
    pub body_set:         HashSet<Point>,
    pub direction:        Direction,
    pub food:             Point,
    pub score:            i32,
    pub alive:            bool,
    pub steps_since_food: i32,
}

impl SnakeState {
    /// Head position (front of deque).
    #[inline]
    pub fn head(&self) -> Point {
        self.body[0]
    }

    /// Tail position (back of deque).
    #[inline]
    pub fn tail(&self) -> Point {
        *self.body.back().unwrap()
    }

    /// Push a new head onto the body, keeping body_set in sync.
    #[inline]
    pub fn push_head(&mut self, p: Point) {
        self.body.push_front(p);
        self.body_set.insert(p);
    }

    /// Pop the tail, keeping body_set in sync.
    /// Note: if the same point appears elsewhere in body (pathological case)
    /// we must NOT remove it from the set.  We only remove when the popped
    /// point no longer appears anywhere in the deque.
    #[inline]
    pub fn pop_tail(&mut self) {
        if let Some(tail) = self.body.pop_back() {
            if !self.body.contains(&tail) {
                self.body_set.remove(&tail);
            }
        }
    }

    /// Rebuild body_set from body (used after clone/restore).
    pub fn rebuild_set(&mut self) {
        self.body_set = self.body.iter().copied().collect();
    }
}
