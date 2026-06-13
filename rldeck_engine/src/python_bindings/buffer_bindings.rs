// rldeck_engine/src/python_bindings/buffer_bindings.rs
//
// Registers the Rust-backed replay buffer and n-step transformer with PyO3.

use pyo3::prelude::*;
use crate::core::replay_buffer::RustPERBuffer;
use crate::core::n_step::RustNStepBuffer;

pub fn register(_py: Python, m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<RustPERBuffer>()?;
    m.add_class::<RustNStepBuffer>()?;
    Ok(())
}
