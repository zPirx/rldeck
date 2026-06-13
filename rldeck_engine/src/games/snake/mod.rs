// rldeck_engine/src/games/snake/mod.rs

// bfs.rs removed — all BFS now lives in core::bfs (no duplicate implementations)
pub mod config;
pub mod multi;
pub mod single;
pub mod state;

pub use config::SnakeConfig;
pub use state::SnakeState;
