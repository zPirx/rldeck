// rldeck_engine/src/core/replay_buffer.rs
//
// High-performance Prioritized Experience Replay (PER) buffer.
//
// Key design choices:
//   • All experience data lives in flat Vec<f32> / Vec<i32> — no Python
//     object overhead, no GIL interaction during add/sample.
//   • The SumTree is a flat array (cache-friendly) rather than a
//     pointer-based tree.
//   • `sample()` returns numpy arrays directly via IntoPyArray so that
//     TensorFlow can consume them with zero extra copies.
//   • Hybrid (CNN + vector) inputs are NOT supported here; use the Python
//     MARLReplayBuffer for those cases.  Single-agent flat-vector PER is
//     the hot-path we are optimising.

use numpy::{IntoPyArray, PyArray1, PyArray2, PyArrayMethods, PyReadonlyArray1};
use pyo3::prelude::*;
use rand::Rng;

// ---------------------------------------------------------------------------
// SumTree
// ---------------------------------------------------------------------------

/// Binary heap stored as a flat array.
/// Index 1 is the root; children of node i are 2i and 2i+1.
/// Leaves start at index `capacity`.
struct SumTree {
    capacity: usize,
    tree: Vec<f32>,
    pub n_entries: usize,
    pub write_ptr: usize,
}

impl SumTree {
    fn new(capacity: usize) -> Self {
        Self {
            capacity,
            tree: vec![0.0_f32; 2 * capacity],
            n_entries: 0,
            write_ptr: 0,
        }
    }

    fn total(&self) -> f32 {
        self.tree[1]
    }

    fn propagate(&mut self, idx: usize, delta: f32) {
        let mut i = idx;
        while i > 1 {
            i /= 2;
            self.tree[i] += delta;
        }
    }

    fn update(&mut self, idx: usize, priority: f32) {
        let delta = priority - self.tree[idx];
        self.tree[idx] = priority;
        self.propagate(idx, delta);
    }

    /// Add a new priority at the current write pointer and advance it.
    fn add(&mut self, priority: f32) {
        let leaf_idx = self.write_ptr + self.capacity;
        self.update(leaf_idx, priority);
        self.write_ptr = (self.write_ptr + 1) % self.capacity;
        if self.n_entries < self.capacity {
            self.n_entries += 1;
        }
    }

    /// Walk the tree to find the leaf whose cumulative priority ≥ `s`.
    ///
    /// CRITICAL: when going right, subtract the left child's sum from `s`
    /// so the search value is relative to the right subtree's range.
    /// Without this subtraction, `s` stays at its original magnitude and
    /// always routes to the rightmost leaf — making PER sample the same
    /// experiences repeatedly and causing exploding loss when the buffer wraps.
    fn retrieve(&self, mut s: f32) -> usize {
        let mut idx = 1usize;
        loop {
            let left = 2 * idx;
            let right = left + 1;
            if left >= self.tree.len() {
                break;
            }
            if s <= self.tree[left] {
                idx = left;
            } else {
                s -= self.tree[left];  // ← THE FIX: adjust s for right subtree
                idx = right;
            }
        }
        idx
    }
}

// ---------------------------------------------------------------------------
// RustPERBuffer — the Python-visible class
// ---------------------------------------------------------------------------

/// Prioritized Experience Replay buffer backed entirely by Rust.
///
/// Drop-in replacement for the Python `PrioritizedReplayBuffer` for
/// flat (1-D) observation spaces.  Hybrid / dict observations still use
/// the Python buffer.
///
/// Construction
/// ------------
/// ```python
/// from rldeck_engine import RustPERBuffer
/// buf = RustPERBuffer(
///     capacity=200_000,
///     obs_dim=44,
///     alpha=0.6,
///     beta_start=0.4,
///     beta_decay_steps=200_000,
/// )
/// ```
#[pyclass(name = "RustPERBuffer")]
pub struct RustPERBuffer {
    tree: SumTree,
    capacity: usize,
    obs_dim: usize,

    // Flat contiguous stores — one element per slot
    states: Vec<f32>,
    next_states: Vec<f32>,
    actions: Vec<i32>,
    rewards: Vec<f32>,
    dones: Vec<f32>,

    // PER hyper-parameters
    alpha: f32,
    beta: f32,
    beta_increment: f32,
    priority_epsilon: f32,
    max_priority: f32,
}

#[pymethods]
impl RustPERBuffer {
    #[new]
    pub fn new(
        capacity: usize,
        obs_dim: usize,
        alpha: f32,
        beta_start: f32,
        beta_decay_steps: usize,
    ) -> Self {
        let n = capacity * obs_dim;
        let beta_increment = if beta_decay_steps > 0 {
            (1.0 - beta_start) / beta_decay_steps as f32
        } else {
            0.0
        };

        Self {
            tree: SumTree::new(capacity),
            capacity,
            obs_dim,
            states: vec![0.0_f32; n],
            next_states: vec![0.0_f32; n],
            actions: vec![0i32; capacity],
            rewards: vec![0.0_f32; capacity],
            dones: vec![0.0_f32; capacity],
            alpha,
            beta: beta_start,
            beta_increment,
            priority_epsilon: 1e-5_f32,
            max_priority: 1.0_f32,
        }
    }

    // ------------------------------------------------------------------
    // Writing
    // ------------------------------------------------------------------

    /// Add a single (s, a, r, s', done) experience.
    ///
    /// Accepts numpy arrays directly via `PyReadonlyArray1` so the caller
    /// (Python) can pass `state` without converting to a Python list first.
    /// Previously the Python side called `list(numpy_array)` which created
    /// a Python list of Python floats that PyO3 then re-converted to Vec<f32>.
    /// Now the path is: numpy array → Rust slice → flat store. Zero copies.
    pub fn add(
        &mut self,
        state: PyReadonlyArray1<f32>,
        action: i32,
        reward: f32,
        next_state: PyReadonlyArray1<f32>,
        done: f32,
    ) -> PyResult<()> {
        let state_slice      = state.as_slice()?;
        let next_state_slice = next_state.as_slice()?;

        let ptr       = self.tree.write_ptr;
        let obs_start = ptr * self.obs_dim;
        let obs_end   = obs_start + self.obs_dim;

        self.states[obs_start..obs_end].copy_from_slice(state_slice);
        self.next_states[obs_start..obs_end].copy_from_slice(next_state_slice);

        self.actions[ptr] = action;
        self.rewards[ptr] = reward;
        self.dones[ptr]   = done;

        let priority = self.max_priority.powf(self.alpha);
        self.tree.add(priority);
        Ok(())
    }

    /// Add multiple experiences at once (vectorised env hot-path).
    ///
    /// Previously this called `self.add()` per experience, which did a
    /// `.to_vec()` heap allocation for every observation slice.  We now
    /// write directly into the flat backing arrays to keep the hot-path
    /// allocation-free.
    ///
    /// `states` and `next_states` are flat arrays of length batch * obs_dim.
    pub fn add_batch(
        &mut self,
        states: Vec<f32>,
        actions: Vec<i32>,
        rewards: Vec<f32>,
        next_states: Vec<f32>,
        dones: Vec<f32>,
    ) {
        let batch = actions.len();
        for i in 0..batch {
            let ptr       = self.tree.write_ptr;
            let src_start = i   * self.obs_dim;
            let dst_start = ptr * self.obs_dim;
            let dst_end   = dst_start + self.obs_dim;

            // Write directly into the flat stores — no intermediate Vec
            self.states[dst_start..dst_end]
                .copy_from_slice(&states[src_start..src_start + self.obs_dim]);
            self.next_states[dst_start..dst_end]
                .copy_from_slice(&next_states[src_start..src_start + self.obs_dim]);

            self.actions[ptr] = actions[i];
            self.rewards[ptr] = rewards[i];
            self.dones[ptr]   = dones[i];

            let priority = self.max_priority.powf(self.alpha);
            self.tree.add(priority);
        }
    }

    // ------------------------------------------------------------------
    // Sampling
    // ------------------------------------------------------------------

    /// Sample `batch_size` experiences.
    ///
    /// Returns a tuple of numpy arrays:
    ///   (states, actions, rewards, next_states, dones, tree_indices, weights)
    ///
    /// `tree_indices` must be passed back to `update_priorities` after the
    /// TF training step.
    pub fn sample<'py>(
        &self,
        py: Python<'py>,
        batch_size: usize,
    ) -> PyResult<(
        Bound<'py, PyArray2<f32>>,  // states       [B, obs_dim]
        Bound<'py, PyArray1<i32>>,  // actions      [B]
        Bound<'py, PyArray1<f32>>,  // rewards      [B]
        Bound<'py, PyArray2<f32>>,  // next_states  [B, obs_dim]
        Bound<'py, PyArray1<f32>>,  // dones        [B]
        Bound<'py, PyArray1<usize>>, // tree_indices [B]
        Bound<'py, PyArray1<f32>>,  // IS weights   [B]
    )> {
        let n = self.tree.n_entries;
        if n == 0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "RustPERBuffer is empty — cannot sample",
            ));
        }
        if batch_size > n {
            return Err(pyo3::exceptions::PyValueError::new_err(format!(
                "batch_size ({batch_size}) > buffer size ({n})"
            )));
        }

        let mut rng = rand::thread_rng();
        let total = self.tree.total();
        let segment = total / batch_size as f32;

        let mut states_out     = vec![0.0_f32; batch_size * self.obs_dim];
        let mut next_states_out = vec![0.0_f32; batch_size * self.obs_dim];
        let mut actions_out    = vec![0i32;     batch_size];
        let mut rewards_out    = vec![0.0_f32;  batch_size];
        let mut dones_out      = vec![0.0_f32;  batch_size];
        let mut tree_idxs      = vec![0usize;   batch_size];
        let mut priorities     = vec![0.0_f32;  batch_size];

        for i in 0..batch_size {
            let lo = segment * i as f32;
            let hi = segment * (i + 1) as f32;
            let s: f32 = rng.gen_range(lo..hi);
            let tree_idx = self.tree.retrieve(s);

            // Map leaf index → data slot
            let data_idx = (tree_idx - self.tree.capacity).min(n - 1);

            let obs_src_start = data_idx * self.obs_dim;
            let obs_src_end   = obs_src_start + self.obs_dim;
            let obs_dst_start = i * self.obs_dim;
            let obs_dst_end   = obs_dst_start + self.obs_dim;

            states_out[obs_dst_start..obs_dst_end]
                .copy_from_slice(&self.states[obs_src_start..obs_src_end]);
            next_states_out[obs_dst_start..obs_dst_end]
                .copy_from_slice(&self.next_states[obs_src_start..obs_src_end]);

            actions_out[i]  = self.actions[data_idx];
            rewards_out[i]  = self.rewards[data_idx];
            dones_out[i]    = self.dones[data_idx];
            tree_idxs[i]    = tree_idx;
            priorities[i]   = self.tree.tree[tree_idx].max(1e-8_f32);
        }

        // Importance-sampling weights: w_i = (N * P_i)^{-β} / max_w
        let min_p = priorities.iter().cloned().fold(f32::INFINITY, f32::min);
        let min_prob = min_p / total;
        let max_weight = (n as f32 * min_prob).powf(-self.beta);

        let weights: Vec<f32> = priorities
            .iter()
            .map(|&p| {
                let prob = p / total;
                let w = (n as f32 * prob).powf(-self.beta);
                w / max_weight
            })
            .collect();

        // Reshape flat vecs into 2-D numpy arrays (no copy)
        let states_np = states_out
            .into_pyarray_bound(py)
            .reshape([batch_size, self.obs_dim])
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;
        let next_states_np = next_states_out
            .into_pyarray_bound(py)
            .reshape([batch_size, self.obs_dim])
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))?;

        Ok((
            states_np,
            actions_out.into_pyarray_bound(py),
            rewards_out.into_pyarray_bound(py),
            next_states_np,
            dones_out.into_pyarray_bound(py),
            tree_idxs.into_pyarray_bound(py),
            weights.into_pyarray_bound(py),
        ))
    }

    // ------------------------------------------------------------------
    // Priority updates
    // ------------------------------------------------------------------

    /// Update priorities after a training step.
    /// `tree_indices` — the values returned by the last `sample()` call.
    /// `td_errors`    — absolute TD errors from the loss computation.
    pub fn update_priorities(&mut self, tree_indices: Vec<usize>, td_errors: Vec<f32>) {
        for (&idx, &err) in tree_indices.iter().zip(td_errors.iter()) {
            let priority = (err.abs() + self.priority_epsilon).powf(self.alpha);
            self.tree.update(idx, priority);
            if priority > self.max_priority {
                self.max_priority = priority;
            }
        }
    }

    /// Anneal beta towards 1.0.  Call once per training step.
    pub fn update_beta(&mut self) {
        self.beta = (self.beta + self.beta_increment).min(1.0_f32);
    }

    // ------------------------------------------------------------------
    // Checkpoint helpers
    // ------------------------------------------------------------------

    /// Return internal state as a Python dict for checkpointing.
    pub fn get_state<'py>(&self, py: Python<'py>) -> PyResult<PyObject> {
        let dict = pyo3::types::PyDict::new_bound(py);
        dict.set_item("capacity", self.capacity)?;
        dict.set_item("obs_dim", self.obs_dim)?;
        dict.set_item("write_ptr", self.tree.write_ptr)?;
        dict.set_item("n_entries", self.tree.n_entries)?;
        dict.set_item("beta", self.beta)?;
        dict.set_item("max_priority", self.max_priority)?;
        dict.set_item("tree", self.tree.tree.clone().into_pyarray_bound(py))?;
        dict.set_item(
            "states",
            self.states[..self.tree.n_entries * self.obs_dim]
                .to_vec()
                .into_pyarray_bound(py),
        )?;
        dict.set_item(
            "next_states",
            self.next_states[..self.tree.n_entries * self.obs_dim]
                .to_vec()
                .into_pyarray_bound(py),
        )?;
        dict.set_item(
            "actions",
            self.actions[..self.tree.n_entries]
                .to_vec()
                .into_pyarray_bound(py),
        )?;
        dict.set_item(
            "rewards",
            self.rewards[..self.tree.n_entries]
                .to_vec()
                .into_pyarray_bound(py),
        )?;
        dict.set_item(
            "dones",
            self.dones[..self.tree.n_entries]
                .to_vec()
                .into_pyarray_bound(py),
        )?;
        Ok(dict.into())
    }

    /// Write the buffer to disk asynchronously.
    ///
    /// Clones the flat Vecs internally and hands them to a background
    /// std::thread.  Returns immediately to the Python caller — the training
    /// loop is never blocked by disk I/O.
    ///
    /// File format: a simple binary layout —
    ///   [header: 6 x u64] capacity, obs_dim, n_entries, write_ptr, beta_bits, max_prio_bits
    ///   [tree:   2*capacity x f32]
    ///   [states: n_entries*obs_dim x f32]
    ///   [next_states: n_entries*obs_dim x f32]
    ///   [actions: n_entries x i32]
    ///   [rewards: n_entries x f32]
    ///   [dones:   n_entries x f32]
    ///
    /// Load with `RustPERBuffer.load_checkpoint(path)`.
    pub fn save_checkpoint_async(&self, path: String) -> PyResult<()> {
        // Clone only the live slice of each array — not the full capacity.
        let n        = self.tree.n_entries;
        let obs_n    = n * self.obs_dim;

        let capacity  = self.capacity;
        let obs_dim   = self.obs_dim;
        let n_entries = n;
        let write_ptr = self.tree.write_ptr;
        let beta      = self.beta;
        let max_prio  = self.max_priority;

        let tree        = self.tree.tree.clone();
        let states      = self.states[..obs_n].to_vec();
        let next_states = self.next_states[..obs_n].to_vec();
        let actions     = self.actions[..n].to_vec();
        let rewards     = self.rewards[..n].to_vec();
        let dones       = self.dones[..n].to_vec();

        // Spawn a background thread — Python loop continues immediately.
        std::thread::spawn(move || {
            use std::io::Write;
            let file = std::fs::File::create(&path);
            match file {
                Err(e) => eprintln!("[RustPERBuffer] checkpoint write failed: {e}"),
                Ok(mut f) => {
                    // Header
                    let header: [u64; 6] = [
                        capacity  as u64,
                        obs_dim   as u64,
                        n_entries as u64,
                        write_ptr as u64,
                        beta.to_bits() as u64,
                        max_prio.to_bits() as u64,
                    ];
                    let header_bytes = unsafe {
                        std::slice::from_raw_parts(
                            header.as_ptr() as *const u8,
                            header.len() * 8,
                        )
                    };
                    if f.write_all(header_bytes).is_err() { return; }

                    // Helper macro: write a slice of any Copy type as raw bytes
                    macro_rules! write_slice {
                        ($slice:expr, $ty:ty) => {{
                            let bytes = unsafe {
                                std::slice::from_raw_parts(
                                    $slice.as_ptr() as *const u8,
                                    $slice.len() * std::mem::size_of::<$ty>(),
                                )
                            };
                            if f.write_all(bytes).is_err() { return; }
                        }};
                    }

                    write_slice!(tree,        f32);
                    write_slice!(states,      f32);
                    write_slice!(next_states, f32);
                    write_slice!(actions,     i32);
                    write_slice!(rewards,     f32);
                    write_slice!(dones,       f32);

                    if let Err(e) = f.flush() {
                        eprintln!("[RustPERBuffer] flush failed: {e}");
                    }
                }
            }
        });

        Ok(())
    }

    /// Load a checkpoint written by `save_checkpoint_async`.
    /// This is synchronous — call it at startup, not during training.
    #[staticmethod]
    pub fn load_checkpoint(path: String) -> PyResult<Self> {
        use std::io::Read;

        let mut f = std::fs::File::open(&path)
            .map_err(|e| pyo3::exceptions::PyFileNotFoundError::new_err(
                format!("Cannot open checkpoint '{path}': {e}")
            ))?;

        // Read header
        let mut header_buf = [0u8; 48]; // 6 * 8 bytes
        f.read_exact(&mut header_buf)
            .map_err(|e| pyo3::exceptions::PyIOError::new_err(e.to_string()))?;

        let header: [u64; 6] = unsafe {
            std::mem::transmute(header_buf)
        };
        let capacity  = header[0] as usize;
        let obs_dim   = header[1] as usize;
        let n_entries = header[2] as usize;
        let write_ptr = header[3] as usize;
        let beta      = f32::from_bits(header[4] as u32);
        let max_prio  = f32::from_bits(header[5] as u32);

        let obs_n = n_entries * obs_dim;

        macro_rules! read_f32_vec {
            ($len:expr) => {{
                let mut v = vec![0f32; $len];
                let bytes = unsafe {
                    std::slice::from_raw_parts_mut(
                        v.as_mut_ptr() as *mut u8,
                        $len * 4,
                    )
                };
                f.read_exact(bytes)
                    .map_err(|e| pyo3::exceptions::PyIOError::new_err(e.to_string()))?;
                v
            }};
        }

        macro_rules! read_i32_vec {
            ($len:expr) => {{
                let mut v = vec![0i32; $len];
                let bytes = unsafe {
                    std::slice::from_raw_parts_mut(
                        v.as_mut_ptr() as *mut u8,
                        $len * 4,
                    )
                };
                f.read_exact(bytes)
                    .map_err(|e| pyo3::exceptions::PyIOError::new_err(e.to_string()))?;
                v
            }};
        }

        let tree_data   = read_f32_vec!(2 * capacity);
        let states_data = read_f32_vec!(obs_n);
        let next_data   = read_f32_vec!(obs_n);
        let actions_data = read_i32_vec!(n_entries);
        let rewards_data = read_f32_vec!(n_entries);
        let dones_data   = read_f32_vec!(n_entries);

        let mut buf = RustPERBuffer::new(capacity, obs_dim, 0.6, beta, 0);
        buf.beta         = beta;
        buf.max_priority = max_prio;
        buf.tree.tree    = tree_data;
        buf.tree.write_ptr  = write_ptr;
        buf.tree.n_entries  = n_entries;
        buf.states[..obs_n].copy_from_slice(&states_data);
        buf.next_states[..obs_n].copy_from_slice(&next_data);
        buf.actions[..n_entries].copy_from_slice(&actions_data);
        buf.rewards[..n_entries].copy_from_slice(&rewards_data);
        buf.dones[..n_entries].copy_from_slice(&dones_data);

        Ok(buf)
    }

    /// Restore buffer state from a checkpoint dict produced by `get_state()`.
    #[staticmethod]
    pub fn from_state(_py: Python, state: &Bound<'_, pyo3::types::PyDict>) -> PyResult<Self> {
        use numpy::PyReadonlyArray1;

        let capacity: usize = state.get_item("capacity")?.unwrap().extract()?;
        let obs_dim: usize  = state.get_item("obs_dim")?.unwrap().extract()?;
        let write_ptr: usize = state.get_item("write_ptr")?.unwrap().extract()?;
        let n_entries: usize = state.get_item("n_entries")?.unwrap().extract()?;
        let beta: f32        = state.get_item("beta")?.unwrap().extract()?;
        let max_priority: f32 = state.get_item("max_priority")?.unwrap().extract()?;

        let tree_arr: PyReadonlyArray1<f32> = state
            .get_item("tree")?.unwrap()
            .extract()?;
        let tree_vec = tree_arr.as_slice()?.to_vec();

        macro_rules! load_vec {
            ($key:expr, $ty:ty) => {{
                let arr: numpy::PyReadonlyArray1<$ty> =
                    state.get_item($key)?.unwrap().extract()?;
                arr.as_slice()?.to_vec()
            }};
        }

        let states_partial     = load_vec!("states",      f32);
        let next_states_partial = load_vec!("next_states", f32);
        let actions_partial    = load_vec!("actions",     i32);
        let rewards_partial    = load_vec!("rewards",     f32);
        let dones_partial      = load_vec!("dones",       f32);

        let mut buf = RustPERBuffer::new(capacity, obs_dim, 0.6, beta, 0);
        buf.beta = beta;
        buf.max_priority = max_priority;

        // Restore tree
        buf.tree.tree = tree_vec;
        buf.tree.write_ptr = write_ptr;
        buf.tree.n_entries = n_entries;

        // Restore data arrays
        let obs_n = n_entries * obs_dim;
        buf.states[..obs_n].copy_from_slice(&states_partial);
        buf.next_states[..obs_n].copy_from_slice(&next_states_partial);
        buf.actions[..n_entries].copy_from_slice(&actions_partial);
        buf.rewards[..n_entries].copy_from_slice(&rewards_partial);
        buf.dones[..n_entries].copy_from_slice(&dones_partial);

        Ok(buf)
    }

    // ------------------------------------------------------------------
    // Dunder methods
    // ------------------------------------------------------------------

    pub fn __len__(&self) -> usize {
        self.tree.n_entries
    }

    pub fn __repr__(&self) -> String {
        format!(
            "RustPERBuffer(capacity={}, obs_dim={}, size={}, beta={:.3})",
            self.capacity, self.obs_dim, self.tree.n_entries, self.beta
        )
    }
}

// ---------------------------------------------------------------------------
// Unit tests (run with `cargo test`)
// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;

    fn make_buf(cap: usize) -> RustPERBuffer {
        RustPERBuffer::new(cap, 4, 0.6, 0.4, 1000)
    }

    #[test]
    fn add_and_len() {
        let mut buf = make_buf(100);
        assert_eq!(buf.__len__(), 0);
        buf.add(vec![0.0; 4], 0, 1.0, vec![0.1; 4], 0.0);
        assert_eq!(buf.__len__(), 1);
    }

    #[test]
    fn circular_overwrite() {
        let mut buf = make_buf(4);
        for i in 0..8 {
            buf.add(vec![i as f32; 4], i as i32, 0.0, vec![0.0; 4], 0.0);
        }
        // Capacity is 4 — n_entries should be capped
        assert_eq!(buf.__len__(), 4);
    }

    #[test]
    fn priority_update_increases_max() {
        let mut buf = make_buf(100);
        buf.add(vec![0.0; 4], 0, 0.0, vec![0.0; 4], 0.0);
        let old_max = buf.max_priority;
        buf.update_priorities(
            vec![buf.tree.capacity], // first leaf index
            vec![99.0],
        );
        assert!(buf.max_priority > old_max);
    }

    #[test]
    fn beta_annealing() {
        let mut buf = RustPERBuffer::new(100, 4, 0.6, 0.4, 10);
        for _ in 0..10 {
            buf.update_beta();
        }
        // After decay_steps the beta should reach 1.0
        assert!((buf.beta - 1.0_f32).abs() < 1e-5);
    }

    #[test]
    fn sumtree_total_matches_sum() {
        let mut t = SumTree::new(8);
        let vals = [1.0, 2.0, 3.0, 4.0_f32];
        for &v in &vals {
            t.add(v);
        }
        let expected: f32 = vals.iter().sum();
        assert!((t.total() - expected).abs() < 1e-5);
    }
}
