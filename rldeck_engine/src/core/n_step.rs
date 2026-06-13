// rldeck_engine/src/core/n_step.rs
//
// N-step discounted return transformer.
//
// This is a direct port of Python's `NStepExperienceTransformer` but runs
// entirely in Rust with no GIL interaction.  The Python agent calls
// `process()` once per env step; completed N-step experiences are returned
// as a list of tuples ready to pass straight to `RustPERBuffer.add()`.
//
// Algorithm
// ---------
// We keep a ring-buffer of the last `n` raw (s, a, r) triples.
//
// Normal step (done=False):
//   • Accumulate into the ring buffer.
//   • Once the buffer has `n` entries, pop the oldest and compute
//       R = r_0 + γ·r_1 + γ²·r_2 + … + γ^{n-1}·r_{n-1}
//   • Emit one experience (s_oldest, a_oldest, R, next_state, done=False).
//
// Terminal step (done=True):
//   • Flush every remaining entry with the terminal state and done=True.
//   • The discount sequence is shortened to however many steps remain.

use pyo3::prelude::*;

/// Single raw step held in the ring buffer.
#[derive(Clone)]
struct RawStep {
    state:  Vec<f32>,
    action: i32,
    reward: f32,
}

/// A completed N-step experience ready to be stored in the replay buffer.
///
/// Returned from Python as a plain tuple:
///   (state, action, n_step_reward, next_state, done)
type Experience = (Vec<f32>, i32, f32, Vec<f32>, bool);

/// N-step return buffer exposed to Python.
///
/// Usage
/// -----
/// ```python
/// from rldeck_engine import RustNStepBuffer
///
/// buf = RustNStepBuffer(n=3, gamma=0.99)
///
/// for state, action, reward, next_state, done in env_loop():
///     experiences = buf.process(state, action, reward, next_state, done)
///     for exp in experiences:
///         per_buffer.add(*exp)
/// ```
#[pyclass(name = "RustNStepBuffer")]
pub struct RustNStepBuffer {
    n:         usize,
    gamma:     f32,
    /// Precomputed [γ⁰, γ¹, …, γ^{n-1}]
    discounts: Vec<f32>,
    /// Ring buffer of raw steps waiting to be folded.
    buffer:    std::collections::VecDeque<RawStep>,
}

#[pymethods]
impl RustNStepBuffer {
    #[new]
    pub fn new(n: usize, gamma: f32) -> Self {
        assert!(n >= 1, "n_step must be at least 1");
        let discounts = (0..n).map(|i| gamma.powi(i as i32)).collect();
        Self {
            n,
            gamma,
            discounts,
            buffer: std::collections::VecDeque::with_capacity(n),
        }
    }

    // ------------------------------------------------------------------
    // Core API
    // ------------------------------------------------------------------

    /// Process one environment step.
    ///
    /// Parameters
    /// ----------
    /// state, next_state : flat list/array of f32
    /// action            : integer action index
    /// reward            : raw (or PBRS-shaped) reward
    /// done              : whether the episode ended
    ///
    /// Returns
    /// -------
    /// A (possibly empty) list of completed experiences.
    /// Each element is a tuple: (state, action, n_step_reward, next_state, done_bool).
    pub fn process(
        &mut self,
        state:      Vec<f32>,
        action:     i32,
        reward:     f32,
        next_state: Vec<f32>,
        done:       bool,
    ) -> Vec<Experience> {
        self.buffer.push_back(RawStep { state, action, reward });
        let mut results: Vec<Experience> = Vec::new();

        if !done {
            // Only emit once we have a full window
            if self.buffer.len() < self.n {
                return results;
            }
            let r = self.fold_return(self.n);
            let oldest = self.buffer.pop_front().unwrap();
            results.push((oldest.state, oldest.action, r, next_state, false));
        } else {
            // Terminal: flush everything that's buffered
            while !self.buffer.is_empty() {
                let remaining = self.buffer.len();
                let r = self.fold_return(remaining);
                let oldest = self.buffer.pop_front().unwrap();
                results.push((oldest.state, oldest.action, r, next_state.clone(), true));
            }
        }

        results
    }

    /// Discard any buffered steps (call at the start of each episode).
    pub fn reset(&mut self) {
        self.buffer.clear();
    }

    /// How many steps are currently queued.
    pub fn buffered_steps(&self) -> usize {
        self.buffer.len()
    }

    pub fn __repr__(&self) -> String {
        format!(
            "RustNStepBuffer(n={}, gamma={:.3}, buffered={})",
            self.n, self.gamma, self.buffer.len()
        )
    }

    // ------------------------------------------------------------------
    // Checkpoint helpers
    // ------------------------------------------------------------------

    /// Serialise internal state.  Returns a dict with Python-native types.
    pub fn get_state<'py>(&self, py: Python<'py>) -> PyResult<PyObject> {
        let dict = pyo3::types::PyDict::new_bound(py);
        dict.set_item("n", self.n)?;
        dict.set_item("gamma", self.gamma)?;
        // Serialise the pending buffer as nested lists
        let pending: Vec<(Vec<f32>, i32, f32)> = self
            .buffer
            .iter()
            .map(|s| (s.state.clone(), s.action, s.reward))
            .collect();
        dict.set_item("pending", pending)?;
        Ok(dict.into())
    }

    /// Restore from a dict produced by `get_state()`.
    #[staticmethod]
    pub fn from_state(state: &Bound<'_, pyo3::types::PyDict>) -> PyResult<Self> {
        let n: usize     = state.get_item("n")?.unwrap().extract()?;
        let gamma: f32   = state.get_item("gamma")?.unwrap().extract()?;
        let pending: Vec<(Vec<f32>, i32, f32)> =
            state.get_item("pending")?.unwrap().extract()?;

        let mut buf = RustNStepBuffer::new(n, gamma);
        for (s, a, r) in pending {
            buf.buffer.push_back(RawStep { state: s, action: a, reward: r });
        }
        Ok(buf)
    }
}

impl RustNStepBuffer {
    /// Compute the discounted sum over `steps` entries from the front of
    /// the deque.  Does **not** pop anything.
    fn fold_return(&self, steps: usize) -> f32 {
        self.buffer
            .iter()
            .take(steps)
            .zip(self.discounts.iter())
            .map(|(step, &discount)| discount * step.reward)
            .sum()
    }
}

// ---------------------------------------------------------------------------
// Unit tests
// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;

    fn make_state(v: f32) -> Vec<f32> {
        vec![v; 4]
    }

    #[test]
    fn n1_emits_every_step() {
        let mut buf = RustNStepBuffer::new(1, 0.99);
        // With n=1 every step should immediately produce one experience
        let exps = buf.process(make_state(0.0), 0, 1.0, make_state(1.0), false);
        assert_eq!(exps.len(), 1);
        assert_eq!(exps[0].2, 1.0); // reward unchanged for n=1
    }

    #[test]
    fn n3_buffers_first_two_steps() {
        let mut buf = RustNStepBuffer::new(3, 0.99);
        for _ in 0..2 {
            let exps = buf.process(make_state(0.0), 0, 1.0, make_state(1.0), false);
            assert!(exps.is_empty(), "should not emit until 3 steps buffered");
        }
    }

    #[test]
    fn n3_correct_return() {
        let mut buf = RustNStepBuffer::new(3, 1.0); // gamma=1 for easy arithmetic
        // Push 3 steps each with reward=2
        for i in 0..3 {
            let exps = buf.process(make_state(i as f32), 0, 2.0, make_state(9.9), false);
            if i < 2 {
                assert!(exps.is_empty());
            } else {
                // On step 2 we should emit: R = 2 + 2 + 2 = 6
                assert_eq!(exps.len(), 1);
                assert!((exps[0].2 - 6.0).abs() < 1e-5, "expected 6.0, got {}", exps[0].2);
            }
        }
    }

    #[test]
    fn done_flushes_all() {
        let mut buf = RustNStepBuffer::new(5, 0.99);
        // Push 3 steps then signal done
        for _ in 0..2 {
            buf.process(make_state(0.0), 0, 1.0, make_state(1.0), false);
        }
        let exps = buf.process(make_state(0.0), 0, 1.0, make_state(1.0), true);
        // All 3 steps should be flushed
        assert_eq!(exps.len(), 3);
        for e in &exps {
            assert!(e.4, "all flushed experiences should have done=True");
        }
    }

    #[test]
    fn reset_clears_buffer() {
        let mut buf = RustNStepBuffer::new(5, 0.99);
        buf.process(make_state(0.0), 0, 1.0, make_state(1.0), false);
        buf.process(make_state(0.0), 0, 1.0, make_state(1.0), false);
        assert_eq!(buf.buffered_steps(), 2);
        buf.reset();
        assert_eq!(buf.buffered_steps(), 0);
    }

    #[test]
    fn discounted_return_with_gamma() {
        // n=2, gamma=0.5, rewards=[4, 2]
        // Expected: 4 + 0.5*2 = 5
        let mut buf = RustNStepBuffer::new(2, 0.5);
        buf.process(make_state(0.0), 0, 4.0, make_state(1.0), false);
        let exps = buf.process(make_state(1.0), 0, 2.0, make_state(2.0), false);
        assert_eq!(exps.len(), 1);
        assert!((exps[0].2 - 5.0).abs() < 1e-5, "expected 5.0, got {}", exps[0].2);
    }
}
