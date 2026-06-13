// rldeck_engine/src/lib.rs
//
// Root of the rldeck_engine crate.
// Registers all Python-visible classes and routes module init.

pub mod core;
pub mod features;
pub mod games;
pub mod python_bindings;
pub mod vec_env;

use pyo3::prelude::*;

#[pymodule]
fn rldeck_engine(py: Python, m: &Bound<'_, PyModule>) -> PyResult<()> {
    // Game environments
    python_bindings::env_bindings::register(py, m)?;

    // High-performance buffer and n-step classes
    python_bindings::buffer_bindings::register(py, m)?;

    // Rayon-parallel vectorized environment
    python_bindings::vec_env_bindings::register(py, m)?;

    Ok(())
}
