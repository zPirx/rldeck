// rldeck_engine/src/core/mod.rs
//
// Core, game-agnostic data structures and algorithms.
// Nothing in this module should have any knowledge of Snake, Tron, or any
// specific game.  It is pure infrastructure.

pub mod bfs;
pub mod grid;
pub mod n_step;
pub mod replay_buffer;
