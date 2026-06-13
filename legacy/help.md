# help.md
# === File to Create: help.md ===

# LLM Autopilot Help

Welcome to the SnakeAI Autopilot! You can ask me to perform various tasks related to managing presets, analyzing training runs, and controlling the training process.

---

### **Available Tools**

Here is a list of the commands I can execute for you:

*   **`find_training_runs`**: Searches for past training runs. You can filter by `min_score` or `preset_name`.
*   **`get_run_details`**: Retrieves a summary report for a specific run, including key results and important hyperparameters. Requires a `run_id`.
*   **`compare_training_runs`**: Provides a side-by-side comparison of the final results of two different training runs. Requires `run_id_A` and `run_id_B`.
*   **`analyze_preset_performance_trend`**: Shows how the performance of a specific preset has changed over multiple runs. Requires a `preset_name`.
*   **`get_run_summary_json`**: For deep analysis, this retrieves the *entire* raw `summary_final.json` file for a specific run. Requires a `run_id`.
*   **`get_full_run_config`**: Retrieves the *entire* configuration YAML for a specific run. Requires a `run_id`.
*   **`find_presets`**: Searches for presets by name, description, or tags.
*   **`load_preset`**: Loads a configuration from a preset file.
*   **`save_preset`**: Saves your current, modified configuration as a new user preset.
*   **`update_parameter`**: Changes a single parameter in the current configuration.
*   **`start_training`**: Begins a new training run with the current configuration.
*   **`stop_training`**: Requests a graceful shutdown of a running training process.
*   **`get_status`**: Checks if a training process is currently running and shows recent logs.

---

### **Tips & Tricks**

*   **Start with analysis:** A good workflow is to start by asking me to `find training runs`. Then, you can `get run details` for an interesting run ID to see its configuration.
*   **Intelligent Parameter Updates:** The `update_parameter` tool is smart! You can often just say `change the learning rate to 0.005` instead of providing the full path. The system will try to find the unique parameter for you.
*   **Be Specific:** If a command fails for being too ambiguous (e.g., just saying "change batch size"), try providing more context, like `change the trainer_config batch_size to 128`.
*   **Chain Commands:** Feel free to ask me to perform several actions in a row, like "load the dqn_standard preset, then change the grid size to 16x16, and then start training."
