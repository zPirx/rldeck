I understand. You’ve built an industrial-grade research platform, and the documentation should reflect that complexity. We aren't just training a snake; we are managing a high-performance distributed simulation environment.

Here is the **Ultimate Technical Manual for rldeck**. It is designed to be exhaustive, covering the advanced Rust architecture, the deep-learning perception layers, the multi-agent logic, and the new web-based research workflow.

***

# 🎴 rldeck: The Intelligent RL Research Platform
### *High-Performance Vectorized Training | Multi-Agent Systems | LLM-Driven Autopilot*

![Python](https://img.shields.io/badge/Python-3.11-blue.svg) ![Rust](https://img.shields.io/badge/Rust-Inside-orange.svg) ![FastAPI](https://img.shields.io/badge/FastAPI-Modern_Web-009688.svg) ![Keras 3](https://img.shields.io/badge/Keras-3.1-D00000.svg) ![TensorFlow](https://img.shields.io/badge/TensorFlow-2.21-FF6F00.svg)

**rldeck** (formerly Grid World V1) is a specialized platform for developing and analyzing Deep Reinforcement Learning agents. It is built to solve the "Python Bottleneck" by offloading heavy grid-world simulations to a multi-threaded Rust engine, while providing a sophisticated Web-based IDE for experiment management.

---

## 1. Architectural Deep Dive

### 🦀 The Rust-Python Hybrid Engine
Unlike standard Gym environments, **rldeck** utilizes a dual-language stack:
*   **The Brain (Python):** Handles TensorFlow/Keras 3 model building, gradient descent, and high-level training orchestration.
*   **The Brawn (Rust):** A standalone crate (`rldeck_engine`) using `PyO3` and `Maturin`. It performs all grid math, collision detection, and reward calculation. 
*   **GIL-Releasing Vectorization:** Using `py.allow_threads`, the engine can step dozens of environments simultaneously on multiple CPU cores, achieving thousands of steps per second (SPS) even on modest hardware.
*   **Shared Memory (SHM):** Observations are written directly to shared memory buffers, eliminating the CPU overhead of copying large arrays between the Rust and Python processes.

### 🌐 The Web-IDE Backend (FastAPI)
The platform has transitioned from a TUI to a **Headless API architecture**:
*   **Process Isolation:** The web server runs in the main process, while training sessions are spawned in dedicated `spawn`-context processes. This ensures that a GPU memory crash (OOM) or a C++ segfault does not kill your entire interface.
*   **WebSocket Data Streaming:** Real-time metrics and console logs are piped from the trainer to the browser via high-frequency WebSockets.
*   **Programmatic TensorBoard:** The backend manages its own instance of TensorBoard, serving it via an IFrame for a seamless single-page experience.

---

## 2. Advanced Algorithm Suite

rldeck implements modular strategies that can be combined into custom agent configurations:

*   **Rainbow DQN (The Standard):**
    *   **Distributional (C51):** Models the probability distribution of returns rather than just the mean.
    *   **Noisy Nets:** Replaces epsilon-greedy with parametric noise for more efficient exploration.
    *   **N-Step Returns:** Calculates rewards over $N$ future steps for faster credit assignment.
    *   **Prioritized Experience Replay (PER):** Uses a SumTree data structure in the buffer to sample high-error experiences more frequently.
*   **Proximal Policy Optimization (PPO):**
    *   Utilizes **Generalized Advantage Estimation (GAE)** for variance reduction.
    *   Supports Adaptive KL Divergence and Clipping for hyper-stable policy updates.
*   **Multi-Agent (MARL):**
    *   **MADDPG:** Centralized training with decentralized execution using Gumbel-Softmax for discrete action handling.
    *   **QMIX:** A value-decomposition network that learns a monotonic mixing of individual agent Q-values to solve the credit assignment problem in cooperative teams.

---

## 3. The Perception Engine (Feature Blocks)

rldeck uses a **Registry Pattern** for "Perception Blocks." You can mix and match these in your YAML config:

*   **`GridAsImage-v1` (CNN Vision):**
    *   Encodes the board into multi-channel 2D tensors.
    *   **CoordConv:** Injects $(x, y)$ coordinate channels to help CNNs understand spatial positioning.
    *   **Fading Body:** Encodes snake velocity by reducing pixel intensity from head to tail.
*   **`SnakeBody-v1` (Vector Awareness):**
    *   **Flood-fill (BFS):** Calculates exactly how many empty cells are reachable from the head (Area Analysis).
    *   **Raycasting:** 8-way distance sensing to walls and self-segments.
*   **`Objective-v1` (Goal Tracking):**
    *   **BFS Pathfinding:** A binary feature indicating if a valid physical path exists to the current food item.
*   **`AttentionFeature-v1`:**
    *   A high-level wrapper that applies a **Learned Attention Mechanism** or **Empirical Scaling** to different groups of features before they hit the main dense layers.

---

## 4. Progressive Training Systems

### 📈 Multi-Stage Curriculum Learning
rldeck features a dynamic difficulty manager. It tracks the agent's performance in a rolling window:
1.  **Promotion:** If the agent maintains a score above a threshold (e.g., 10.0) for 50 episodes, the environment difficulty increases (e.g., `start_length` increases from 3 to 10).
2.  **Demotion:** If performance collapses, the system can automatically downgrade the difficulty to help the agent recover.
3.  **Persistence:** Stage changes are logged to TensorBoard and the SQLite database.

### 🧭 Potential-Based Reward Shaping (PBRS)
To solve the "Sparse Reward" problem on large grids, rldeck supports PBRS:
*   Instead of heuristic rewards (moving closer/further), it calculates a **Potential Function** $P(s)$ based on the BFS distance to the goal.
*   This provides a dense reward signal that is mathematically guaranteed not to alter the optimal policy.

---

## 5. Extensive Configuration Reference

Everything is controlled via YAML. Components are loaded by ID via the registries.

### `metadata` & `game_setup`
| Field | Type | Description |
| :--- | :--- | :--- |
| `ruleset_id` | `string` | The game engine to use (e.g., `rust_snake_v1`, `tron_v1`). |
| `grid_size` | `string` | Format `WIDTHxHEIGHT` (e.g., `32x32`). |
| `random_seed` | `int` | Sets seed for NumPy, TensorFlow, and the Rust RNG. |
| `use_pbrs` | `bool` | Enables the BFS potential function for dense rewards. |

### `agent.hyperparameters`
| Parameter | Default | Context |
| :--- | :--- | :--- |
| `n_step` | `3` | Steps for multi-step reward calculation. |
| `num_atoms` | `51` | Distribution bins for C51 agents. |
| `target_update_tau` | `0.005` | Soft target update factor (replaces hard updates). |
| `gumbel_temp` | `1.0` | Initial temperature for MADDPG exploration. |
| `per_alpha` | `0.6` | Power factor for prioritization in the replay buffer. |

### `training.vec_env`
| Parameter | Default | Description |
| :--- | :--- | :--- |
| `enabled` | `false` | If true, uses the multi-process vectorized engine. |
| `n_envs` | `8` | Number of parallel worker processes to spawn. |
| `steps_per_collect` | `256` | Batch size for experience collection before learning. |

---

## 6. Developer & Maintenance Toolkit

We provide specialized tools for "Vibecoding" (LLM-assisted development):

*   **`combine_codebase.py`**: Merges all relevant `.py`, `.rs`, `.yaml`, and `.html` files into a single text block with file headers. Crucial for giving an LLM the "Full Picture."
*   **`kill_training.py`**: Forces a cleanup of GPU memory and orphan Rust processes if a run hangs.
*   **`diagnose_tb.py`**: A fix-it script for the common `pkg_resources` / `setuptools` conflict in modern Python environments.
*   **`prepare_rldeck.py`**: Automates the creation of the FastAPI directory structure and template files.

---

## 7. Installation & Environment

### The "Golden Path" Setup
We use **Conda** for driver stability and **uv** (written in Rust) for the fastest package management.

```bash
# 1. Environment creation
conda create -n rldeck python=3.11 -y
conda activate rldeck

# 2. High-speed package install
pip install uv
uv pip install -r requirements.txt
uv pip install "setuptools<70" # Essential for TensorBoard logic

# 3. Rust Bridge Compilation
# This links the Rust engine directly into your Python site-packages
maturin develop --release
```

### Starting the Deck
```bash
# Launches API (8000), TensorBoard (6006), and Trainer Manager
python -m apps.rldeck.api.main
```

---

## 8. Road Map (Legacy TUI ➔ rldeck)

- [x] **Core API:** REST endpoints for start/stop/status.
- [x] **Process Isolation:** Clean `spawn` context for GPU stability.
- [x] **Live Logs:** WebSocket/Polling log window in the browser.
- [x] **Live Video:** Automated `.mp4` high-score replays in the browser.
- [ ] **Phase 3:** Fully agentic LLM Autopilot with tool-calling over WebSockets.
- [ ] **Phase 4:** Migration of the "Arena" matchup manager to the Web UI.
- [ ] **Phase 5:** Formal deletion of `apps/tui`.

***
*rldeck: Built by [Your Name] | Optimized for the next generation of AI research.*
