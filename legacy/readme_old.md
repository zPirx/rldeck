# readme.md
# Grid World: An Extensible Reinforcement Learning Framework

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)![TensorFlow](https://img.shields.io/badge/TensorFlow-2.x-orange.svg)![Textual](https://img.shields.io/badge/Textual-TUI-purple.svg)

Grid World is a modular and extensible framework for developing, training, and analyzing reinforcement learning agents in grid-based environments. It features a powerful Textual User Interface (TUI) for interactive configuration, live monitoring, and results management, alongside a robust command-line interface for batch training.

The framework is designed with a clear separation of concerns, allowing developers to easily add new games, algorithms, and features without modifying the core engine.

 <!-- It is highly recommended to add a screenshot of your TUI here -->

## 1. Core Features

*   **Modular by Design:** The core environment engine is completely generic. All game logic (e.g., Snake, Pacman) is encapsulated in self-contained `RuleSet` modules.
*   **Multiple RL Algorithms:** Ships with battle-tested implementations of:
    *   **DDQN** (Double Deep Q-Network) with Prioritized Experience Replay (PER)
    *   **Rainbow DQN** (C51, Noisy Nets, N-Step Returns)
    *   **PPO** (Proximal Policy Optimization)
*   **Powerful Textual UI:** A sophisticated terminal-based interface for:
    *   Loading, editing, and saving configuration presets.
    *   Live monitoring of training metrics with real-time plots and KPIs.
    *   Browsing and managing past training runs.
    *   Launching and controlling the model server for LLM integration.
*   **LLM Autopilot:** Integrate Large Language Models (like Qwen3 or others via llama.cpp) to analyze results, suggest hyperparameter changes, and even modify configurations using natural language.
*   **Extensible:** Easily add new games, agent algorithms, feature extractors, or UI components by following the established base classes and registry patterns.

## 2. Getting Started

Follow these steps to set up and run the project on your local machine.

### Prerequisites

*   Python 3.9 or higher
*   Git

### Installation

This project supports multiple installation methods depending on your needs. A virtual environment is strongly recommended for all methods.

1.  **Clone the repository:**
    ```bash
    git clone <your-repository-url>
    cd Grid_World_V1
    ```

2.  **Create and activate a virtual environment:**
    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows, use `venv\Scripts\activate`
    ```

3.  **Install Dependencies:**

    #### Recommended Method (for Developers)
    The best way to install for development is using `pip` in **editable mode**. This installs all core dependencies from `pyproject.toml` and allows you to edit the source code without needing to reinstall.
    ```bash
    pip install -e .
    ```
    After this, you should install the development dependencies for testing and code formatting:
    ```bash
    pip install -r requirements-dev.txt
    ```

    #### Alternative Method (for Standard Users)
    If you just want to run the application without developing it, you can use the `requirements.txt` file for a more traditional installation.
    ```bash
    pip install -r requirements.txt
    ```

    #### GPU Support (NVIDIA CUDA)
    By default, the project installs the standard CPU version of TensorFlow for maximum compatibility. If you have an NVIDIA GPU with the appropriate CUDA and cuDNN drivers installed on your system, you can enable GPU acceleration with the following steps:

    1.  First, ensure any existing CPU-only version of TensorFlow is removed:
        ```bash
        pip uninstall tensorflow
        ```
    2.  Then, install the GPU-compatible version. The exact package may vary, so please consult the official TensorFlow documentation. A common method is:
        ```bash
        pip install "tensorflow[and-cuda]"
        ```
    > **Important:** This step will only succeed if your NVIDIA drivers, CUDA Toolkit, and cuDNN libraries are correctly installed and compatible with the TensorFlow version being installed. Please refer to the [official TensorFlow documentation](https://www.tensorflow.org/install/pip) for a definitive guide.

    #### Optional: Dependencies for Standalone Tools
    Some scripts in the `tools/` directory have extra dependencies that are not part of the core application.
    
    *   **External QT Plotter:** The `live_plotter_qt.py` script requires `PyQt6`. It is typically installed as part of `pyqtgraph`, which can be installed via pip if needed.
        ```bash
        pip install pyqtgraph
        ```

## 3. How to Use

You can interact with the framework through the Textual User Interface (TUI) or the Command-Line Interface (CLI).

### Running the Textual User Interface (TUI)

The TUI is the primary way to interact with the framework. To launch the TUI and pre-load the Snake game, run:
```bash
# Make sure your virtual environment is activated
source ./venv/bin/activate

# Launch the TUI
python run_tui.py --game snake
```

### Debugging the TUI

Textual has powerful built-in debugging tools.

1.  **Run the Console:** In one terminal, start the Textual console to view logs and inspect the UI tree.
    ```bash
    source ./venv/bin/activate
    textual console --port 8081
    ```

2.  **Run the App in Dev Mode:** In a second terminal, run the app with the `--dev` flag. This enables live CSS editing and connects to the console.
    ```bash
    source ./venv/bin/activate
    textual run --dev run_tui.py --game snake
    ```

### Running Training from the CLI

The CLI is ideal for running training sessions in a non-interactive environment.

**Example: Train a standard DQN agent in Snake**
```bash
python src/main_cli.py train --config configs/snake/single/dqn_standard.yaml
```

**Common CLI Arguments:**
*   `--config`: (Required) Path to the run configuration file.
*   `--output_dir`: Override the output directory specified in the config.
*   `--num_episodes`: Override the number of training episodes.
*   `--device`: Specify the compute device (`cpu`, `gpu`, `auto`).
*   `--resume_from_checkpoint`: Path to a checkpoint directory to resume training.

## 4. Advanced Usage & External Tools

### Setting Up the LLM Server (for Autopilot)

The LLM Autopilot feature connects to an external model server, such as a `llama.cpp` instance. You can start this server manually or manage it directly from the TUI.

**Example manual server launch command:**
```bash
./llama-server -m /models/unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF/Qwen3-Coder-30B-A3B-Instruct-UD-Q4_K_XL.gguf -c 16000 -ngl 35
```
> **Tip:** This process can be configured and launched much more easily from the **Server Tab** within the TUI.

### Running the External Metrics Plotter

An alternative, external metrics viewer using PyQt is available. It listens for UDP broadcasts from the trainer.
```bash
python tools/live_plotter_qt.py
```

## 5. Developer Tools & Scripts

The `tools/` directory contains scripts for project management, code refactoring, and interacting with LLMs.

### Tools for "Vibecoding" with LLMs

These scripts are designed to package your codebase into a format that can be easily fed to a Large Language Model for analysis, refactoring, or feature implementation.

*   **`list_files.py`**: Generates a `project_structure.txt` file, providing a clean overview of the project layout for the LLM.
*   **`combine_codebase.py`**: Aggregates all source code from the project into a single `_combined_codebase.txt` file. This is the primary tool for providing full context to an LLM.

### Utility and Refactoring Scripts

*   **`refactor_clean_codebase.py`**: A powerful script to programmatically clean up the codebase by removing boilerplate comments and standardizing file headers.
*   **`codedrop.py`**: A dedicated TUI application for applying code patches (e.g., generated by an LLM) to your files. It supports backups, diff previews, and Git integration.

### Cleaning the Workspace

To remove temporary Python cache files from the entire project, you can run:
```bash
find . -type d -name "__pycache__" -exec rm -r {} +
```
> **Tip:** A safer way to perform this and other cleanup operations is through the **Workspace Tab** in the TUI, which provides guided utilities.

## 6. Project Structure

The project is organized into several key directories:

*   **`src/`**: Contains the core backend logic for the framework.
    *   `src/agents/`: Implementations of RL algorithms (DQN, PPO, etc.).
    *   `src/core/`: Base classes, component registries, and core data structures.
    *   `src/environments/`: The generic `GridWorldEnv` engine.
    *   `src/features/`: Feature extractor modules that convert game state to agent input.
    *   `src/models/`: Neural network architectures and building blocks.
    *   `src/rulesets/`: The complete game logic for different games (e.g., Snake).
    *   `src/training/`: The training loop, session builder, and output management.
*   **`tui_app/`**: Contains all code related to the Textual UI, including tabs, widgets, and services.
*   **`configs/`**: Contains the default, version-controlled configuration presets for different games and agents. **Do not edit these directly.**
*   **`workspace/`**: Your personal workspace for experimentation. This directory is ignored by Git.
    *   `workspace/presets/`: Your custom-saved presets.
    *   `workspace/models/`: Configuration files for LLM models.
    *   `workspace/user_data/`: UI settings and other user-specific data.
    *   `workspace/metadata.db`: An SQLite database that tracks all your training runs and presets.
*   **`output/`**: The default directory where all training run artifacts (checkpoints, videos, logs) are saved. This directory is ignored by Git.
*   **`tools/`**: A collection of helpful utility scripts for project management (e.g., code cleaning, refactoring).
*   **`tests/`**: Unit and integration tests for the framework.


## 7. Complete Configuration Reference

This guide provides a detailed list of all configurable parameters available in the YAML preset files. All parameters can be changed interactively inside the TUI.

While the command-line interface provides convenient flags to override a few common settings (like `--num_episodes`), the YAML file is the definitive source of truth for all aspects of a training run. To conduct experiments, you can create a new `.yaml` file in your `workspace/presets` directory or use the dedicated CLI flags to override a base preset for a single run.

The following tables document all the parameters you can define within your configuration files.

### `metadata` Section
This section contains high-level information about the training run.

| Parameter          | Type          | Description                                                               |
| ------------------ | ------------- | ------------------------------------------------------------------------- |
| `user_description` | `string`      | A brief, human-readable description of the run's purpose.                 |
| `game_name`        | `string`      | The name of the game being played (e.g., `snake`).                        |
| `tags`             | `list[string]`| A list of tags for searching and filtering runs (e.g., `10x10`, `ppo`).     |
| `random_seed`      | `integer`     | A seed for all random number generators to ensure run reproducibility.    |

### `game_setup` Section
Defines the environment and the rules of the game.

| Parameter        | Type           | Description                                                                        |
| ---------------- | -------------- | ---------------------------------------------------------------------------------- |
| `ruleset`        | `string`       | The ID of the game ruleset to use (e.g., `snake_v1`).                              |
| `grid_size`      | `string`       | The grid dimensions in `WIDTHxHEIGHT` format (e.g., `10x10`).                      |
| `ruleset_params` | `dict`         | A dictionary of parameters specific to the chosen ruleset. See below for `snake_v1` examples. |

#### `ruleset_params` for `snake_v1`
| Parameter                     | Type      | Description                                                                              |
| ----------------------------- | --------- | ---------------------------------------------------------------------------------------- |
| `reward_food`                 | `float`   | The large positive reward given for eating food.                                         |
| `reward_death`                | `float`   | The large negative penalty for dying via collision or timeout.                           |
| `reward_step`                 | `float`   | A small, often negative, reward given for every step taken to encourage efficiency.      |
| `use_pbrs`                    | `boolean` | If `true`, enables Potential-Based Reward Shaping and disables heuristic rewards.        |
| `pbrs_scale_factor`           | `float`   | The scaling factor for the PBRS potential function (distance to food).                   |
| `clip_rewards_for_rainbow`    | `boolean` | If `true`, clips all rewards to `[-1, 0, 1]`. **Must be `false` if using PBRS.**       |
| `reward_win` / `reward_lose`  | `float`   | (MARL) Rewards for winning or losing a head-to-head match.                               |

### `agent` Section
This is the most complex section, defining the agent's architecture, learning algorithm, and hyperparameters.

| Parameter         | Type          | Description                                                                    |
| ----------------- | ------------- | ------------------------------------------------------------------------------ |
| `type`            | `string`      | The agent setup type. Must be `single` or `multi`.                             |
| `algorithm`       | `string`      | The learning algorithm ID (e.g., `ddqn_per`, `rainbow`, `ppo`).                |
| `model`           | `dict`        | Defines the neural network architecture. See `agent.model` below.              |
| `perception`      | `list[dict]`  | A list of feature extractor blocks. See `agent.perception` below.              |
| `hyperparameters` | `dict`        | Algorithm-specific hyperparameters. See detailed tables below.                 |

#### `agent.model`
| Parameter                           | Type           | Description                                                                         |
| ----------------------------------- | -------------- | ----------------------------------------------------------------------------------- |
| `type`                              | `string`       | The type of model architecture, e.g., `standard_mlp` or `attention_mlp`.            |
| `body_layers` / `head_layers`       | `list[dict]`   | A list of dictionaries, each defining a dense layer (`{units: 256, activation: "relu"}`).|
| `attention_heads`                   | `integer`      | (For `attention_mlp`) The number of heads in the self-attention layer.                |
| `use_noisy_dense_on_last_n_layers`  | `integer`      | Enables Noisy Nets for exploration on the final N layers of the network.            |

#### `agent.perception`
This is a list of feature blocks. Each block is a dictionary with a `type`.
Available types: `CoreGrid-v1`, `Objective-v1`, `SnakeBody-v1`, `MultiAgent-v1`.

#### `agent.hyperparameters` (DQN-Based Agents: `ddqn_per`, `rainbow`)
| Parameter                     | Type      | Description                                                                  |
| ----------------------------- | --------- | ---------------------------------------------------------------------------- |
| `learning_rate`               | `float`   | The learning rate for the Adam optimizer.                                    |
| `gamma`                       | `float`   | The discount factor for future rewards (0.0 to 1.0).                         |
| `n_step`                      | `integer` | The number of steps for N-step returns. `1` is standard DQN.                 |
| `epsilon_start` / `epsilon_end`| `float`   | The starting and final values for epsilon in epsilon-greedy exploration.     |
| `epsilon_decay_rate`          | `float`   | The multiplicative factor for decaying epsilon each episode.                 |
| `target_update_freq_steps`    | `integer` | The number of training steps between updates to the target network.          |
| `per_alpha`                   | `float`   | The priority exponent for Prioritized Experience Replay (PER).               |
| `per_beta_start`              | `float`   | The initial value of beta for importance sampling correction in PER.         |
| `num_atoms`                   | `integer` | **(Rainbow only)** Number of atoms for the C51 distributional value function.  |
| `v_min` / `v_max`             | `float`   | **(Rainbow only)** The min and max values of the distributional support.       |

#### `agent.hyperparameters` (PPO Agent)
| Parameter           | Type      | Description                                                              |
| ------------------- | --------- | ------------------------------------------------------------------------ |
| `learning_rate`     | `float`   | The learning rate for the Adam optimizer.                                |
| `gamma`             | `float`   | The discount factor for future rewards (0.0 to 1.0).                     |
| `clip_epsilon`      | `float`   | The clipping range for the importance ratio in the PPO objective.        |
| `lambda_gae`        | `float`   | The lambda parameter for Generalized Advantage Estimation (GAE).         |
| `value_loss_coef`   | `float`   | The coefficient for the value function loss in the total loss.           |
| `entropy_coef`      | `float`   | The coefficient for the entropy bonus, which encourages exploration.     |
| `max_grad_norm`     | `float`   | The maximum norm for clipping gradients to prevent them from exploding.    |

#### `agent.hyperparameters` (MADDPG Agent Team)
| Parameter                     | Type      | Description                                                              |
| ----------------------------- | --------- | ------------------------------------------------------------------------ |
| `actor_learning_rate`         | `float`   | The learning rate for the actor (policy) networks.                       |
| `critic_learning_rate`        | `float`   | The learning rate for the critic (Q-value) networks.                     |
| `gamma`                       | `float`   | The discount factor for future rewards (0.0 to 1.0).                     |
| `tau`                         | `float`   | The soft update factor for the target networks (e.g., 0.005).            |
| `gumbel_temp_start` / `gumbel_temp_end` | `float` | The start and end temperatures for Gumbel-Softmax exploration.       |
| `gumbel_temp_decay_steps`     | `integer` | The number of training updates over which to anneal the temperature.     |

### `training` Section
Defines the parameters for the training loop and data management.

| Parameter                 | Type           | Description                                                                           |
| ------------------------- | -------------- | ------------------------------------------------------------------------------------- |
| `num_episodes`            | `integer`      | The total number of episodes to train for.                                            |
| `max_steps_per_episode`   | `integer`      | The maximum number of steps an episode can last before being truncated.               |
| `replay_buffer`           | `dict`         | Defines the replay buffer type (`uniform` or `per`) and `size`.                       |
| `batch_size`              | `integer`      | The number of experiences to sample for each learning step.                           |
| `train_frequency_steps`   | `integer`      | Perform a learning update every N environment steps.                                  |
| `min_buffer_for_training` | `integer`      | Number of experiences to collect before learning begins. **Should be `0` for PPO.** |



### CLI Usage Guide & Examples

Here are some practical examples demonstrating how to combine these arguments for different scenarios.

#### 1. Basic Training Run

This is the most common use case. It starts a training session using the exact parameters defined in the specified configuration file.

```bash
python src/main_cli.py train --config configs/snake/single/ppo_standard_snake.yaml
```

#### 2. Quick Experiment with Overrides

This is useful for testing a change without editing the preset file. Here, we run the PPO agent for only 500 episodes and save the results to a temporary directory.

```bash
python src/main_cli.py train \
  --config configs/snake/single/ppo_standard_snake.yaml \
  --num_episodes 500 \
  --output_dir output/temp_experiments
```

#### 3. Ensuring a Reproducible Run

To ensure a run is as reproducible as possible, set a specific random seed. This will override any seed defined in the config file.

```bash
python src/main_cli.py train \
  --config configs/snake/single/dqn_standard.yaml \
  --seed 1337
```

#### 4. Resuming Training from a Checkpoint

If a run was interrupted or you want to continue training a specific agent, you can resume from a saved checkpoint. Point the `--resume_from_checkpoint` argument to the specific checkpoint folder (not the parent `checkpoints` directory).

```bash
python src/main_cli.py train \
  --config output/snake/single_agent/ddqn-per_10x10_53dc/run_config_resolved.json \
  --resume_from_checkpoint output/snake/single_agent/ddqn-per_10x10_53dc/checkpoints/chkpt_ep002000_final
```
> **Note:** When resuming, it's best practice to use the `run_config_resolved.json` from the run's output directory to ensure all settings are identical.

#### 5. Forcing a Specific Compute Device

If you have a GPU but want to force a run on the CPU for debugging or comparison, you can use the `--device` flag.

```bash
# Force training on the CPU
python src/main_cli.py train \
  --config configs/snake/single/rainbow_attention_snake.yaml \
  --device cpu
```

#### 6. Combining Multiple Overrides

You can combine any of the flags to create a highly specific training command.

```bash
# Resume a run, continue for 5000 more episodes, and save to a new directory
python src/main_cli.py train \
  --config output/snake/single_agent/finetune_ddqn-per_53dc_user_1f63/run_config_resolved.json \
  --resume_from_checkpoint output/snake/single_agent/finetune_ddqn-per_53dc_user_1f63/checkpoints/chkpt_ep002400_final \
  --num_episodes 7400 \
  --output_dir output/continued_runs/run_1f63_continued
```
---

## 8. Dependencies

This project is built on a foundation of powerful open-source libraries. The core dependencies are managed in `pyproject.toml` and mirrored in `requirements.txt`.

| Library                  | Primary Use                                     |
| ------------------------ | ----------------------------------------------- |
| **TensorFlow**           | Core deep learning and automatic differentiation. |
| **TensorFlow Probability** | For probabilistic models and distributions (used in PPO). |
| **Textual**              | The framework for the entire Textual User Interface (TUI). |
| **textual-plotext**      | Enables plotting directly within the TUI.         |
| **Pygame**               | Used for rendering game visuals in the Arena.   |
| **Pydantic**             | For robust data validation and configuration management. |
| **NumPy**                | The fundamental package for scientific computing. |
| **PyYAML**               | For parsing all `.yaml` configuration files.    |
| **HTTPX**                | A modern, async-capable HTTP client for LLM API calls. |
| **Imageio**              | For saving training videos as `.mp4` files.     |
| **tqdm**                 | Provides progress bars for video saving.        |
| **absl-py**              | Application framework and flags library from Google. |


For a full list of development dependencies, please see the `requirements-dev.txt` file.

---

### Guide to Customizing Visual Effects

**Tunable Parameters per Effect:**

#### **Complementary Pulse (`complementary`)**

*   `lifetime`: Duration of the pulse (default: 4).
*   `speed`: How fast the pulse travels (default: 2).
*   `width`: The width of the pulse's glow (default: 1).
*   `intensity`: How much to blend towards the complementary color (0.0 to 1.0+) (default: 1.0).

#### **Traveling Pulse (`traveling`)**

*   `lifetime`: Duration of the pulse (default: 4).
*   `speed`: How fast the pulse travels (default: 2).
*   `width`: The width of the pulse's glow (default: 1.5).
*   `base_intensity`: The starting brightness multiplier (default: 1).
*   `tail_intensity_multiplier`: How much the intensity increases as the pulse travels down the tail (default: 0.0).

#### **Simple Particles (`simple_particles`)**

*   `count`: Number of particles per explosion (default: 7).
*   `lifetime`: Max lifetime of particles in frames (default: 25).
*   `speed`: Initial explosion velocity (default: 2.0).
*   `gravity`: Downward acceleration per frame (default: 0.15).
*   `size_divisor`: Controls particle size (`block_size / divisor`). Smaller values mean larger particles (default: 6.0).
