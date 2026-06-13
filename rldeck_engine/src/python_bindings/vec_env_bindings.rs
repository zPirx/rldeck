// rldeck_engine/src/python_bindings/vec_env_bindings.rs
//
// Registers RustVecEnv with the Python module.

use pyo3::prelude::*;
use crate::vec_env::RustVecEnv;

pub fn register(_py: Python, m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<RustVecEnv>()?;
    Ok(())
}
