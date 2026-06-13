# apps/tui/services/autopilot_service.py
import uuid
import os
import json
import yaml
import importlib.util
import inspect
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable, Tuple

from textual.app import App

from src.utils.llm_tool_generator import generate_tool_schema_from_method
from ..ui.view_models import ConfigViewModel
from ..ui.messages import ConfigChanged
from src.services.llm.llm_connector import LLMConnector, LLMError

# How many conversation turns to send to the LLM (not counting system prompt).
CONVERSATION_HISTORY_LIMIT = 20


class AutopilotService:
    def __init__(self, app: App, view_model: ConfigViewModel,
                 llm_connector: LLMConnector, code_dir: str):
        self.app = app
        self.view_model = view_model
        self.llm_connector = llm_connector
        self.dynamic_code_dir = code_dir

        # Autonomous Loop State
        self.autonomous_loop_active = False
        self.experiments_remaining = 0
        self.experiment_goal = ""

        self._custom_tool_methods: Dict[str, Callable] = {}

        # FIXED: System prompt updated to prevent redundant output of tool results
        self._toolset_system_prompt: str = (
            "You are an expert AI assistant in a reinforcement learning IDE. "
            "Your tools output perfectly formatted Markdown data (tables, lists). "
            "IMPORTANT: When a tool provides a data display, the user sees it instantly. "
            "In your following response, DO NOT repeat the data or recreate the table. "
            "Simply analyze the findings or suggest the next step."
        )
        self.toolsets_dir = "workspace/toolsets"

        self._built_in_tool_methods: Dict[str, Callable] = {
            name: method
            for name, method in inspect.getmembers(self, inspect.iscoroutinefunction)
            if name.startswith("_tool_")
        }

    # ------------------------------------------------------------------
    # Toolset loading
    # ------------------------------------------------------------------

    def load_toolset_for_model(self, model_config: Dict[str, Any]):
        """
        Dynamically loads a toolset module for the selected model.
        Prevents redundant loading and silences notifications for repeated calls.
        """
        model_display_name = model_config.get("model_name", "Model")
        toolset_filename = model_config.get("toolset_file", "default_tools.py")

        # 1. GUARD: Check if the toolset is already in memory
        if hasattr(self, "_current_toolset_name") and self._current_toolset_name == toolset_filename:
            # SILENT RETURN: The tools are already there.
            # We don't notify here to prevent startup/save spam.
            return

        toolset_path = os.path.join(self.toolsets_dir, toolset_filename)
        self._custom_tool_methods.clear()

        try:
            if not os.path.exists(toolset_path):
                # Fallback to default
                toolset_filename = "default_tools.py"
                toolset_path = os.path.join(self.toolsets_dir, toolset_filename)
                if not os.path.exists(toolset_path):
                    return

            spec = importlib.util.spec_from_file_location(toolset_filename, toolset_path)
            if not spec or not spec.loader:
                raise ImportError(f"Could not create module spec for {toolset_path}")

            tool_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(tool_module)

            if hasattr(tool_module, "SYSTEM_PROMPT"):
                self._toolset_system_prompt = tool_module.SYSTEM_PROMPT
            else:
                self._toolset_system_prompt = "You are a helpful AI assistant."

            for name, method in inspect.getmembers(tool_module, inspect.isfunction):
                if name.startswith("_tool_"):
                    def injected_tool_wrapper(tool_func, service_instance):
                        return lambda args: tool_func(service_instance, args)
                    self._custom_tool_methods[name] = injected_tool_wrapper(method, self)

            # 2. Update state and notify ONLY for a fresh load
            self._current_toolset_name = toolset_filename
            self.app.notify(f"Model: {model_display_name} | Tools: {toolset_filename}")

        except Exception as e:
            self._current_toolset_name = None
            self.app.notify(f"Error loading toolset: {e}", severity="error")

    # ------------------------------------------------------------------
    # Schema generation
    # ------------------------------------------------------------------

    def get_active_tools(self) -> List[Dict[str, Any]]:
        """Generates OpenAI-compatible tool schemas from all _tool_* methods."""
        all_tool_methods = {**self._built_in_tool_methods, **self._custom_tool_methods}
        schemas: List[Dict[str, Any]] =[]

        for method in all_tool_methods.values():
            try:
                # Bypass lambda wrappers by inspecting __closure__
                if hasattr(method, "__closure__") and method.__closure__:
                    original_func = next(
                        (c.cell_contents for c in method.__closure__
                         if inspect.isfunction(c.cell_contents)
                         and c.cell_contents.__name__.startswith("_tool_")),
                        method,
                    )
                else:
                    original_func = method

                schema = generate_tool_schema_from_method(original_func)
                schemas.append(schema)
            except ValueError:
                continue

        return schemas

    def get_active_system_prompt(self) -> str:
        return self._toolset_system_prompt

    def get_conversation_history_slice(
        self, history: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        return history[-CONVERSATION_HISTORY_LIMIT:]

    # ------------------------------------------------------------------
    # Hooks & Dispatchers
    # ------------------------------------------------------------------

    def on_run_completed(self, run_id: str):
        """Called by the main app when a training run finishes."""
        if not self.autonomous_loop_active:
            return

        self.experiments_remaining -= 1

        def _trigger():
            try:
                from ..tabs.llm_autopilot_tab import LLMAutopilotTab
                llm_tab = self.app.query_one(LLMAutopilotTab)
                llm_tab.inject_autonomous_prompt(run_id, self.experiments_remaining, self.experiment_goal)
            except Exception as e:
                self.app.notify(f"Failed to trigger autonomous loop: {e}", severity="error")

        self.app.call_later(_trigger)

    async def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> str:
        """Dispatches a tool call to the appropriate _tool_* method."""
        tool_method = self._built_in_tool_methods.get(f"_tool_{tool_name}")
        if not tool_method:
            tool_method = self._custom_tool_methods.get(f"_tool_{tool_name}")

        if tool_method:
            return await tool_method(arguments)

        return f"Error: Tool '{tool_name}' does not exist."

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_run_output_path(self, run_id: str) -> Optional[str]:
        """
        Retrieves the output directory for a run.
        FIXED: Now attempts fuzzy matching for hyphen/underscore swaps.
        """
        details = self.view_model.metadata_manager.get_run_details(run_id)
        if not details:
            # Try fuzzy swap
            alt_id = run_id.replace("-", "_") if "-" in run_id else run_id.replace("_", "-")
            details = self.view_model.metadata_manager.get_run_details(alt_id)

        return details.get("output_path") if details else None

    def _get_all_valid_paths(self, d: Dict[str, Any], prefix: str = "") -> List[str]:
        """Recursively maps all valid dot-paths in a configuration dictionary."""
        paths =[]
        for k, v in d.items():
            path = f"{prefix}.{k}" if prefix else k
            paths.append(path)
            if isinstance(v, dict):
                paths.extend(self._get_all_valid_paths(v, path))
        return paths

    # ------------------------------------------------------------------
    # Built-in tools
    # ------------------------------------------------------------------

    async def _tool_show_help(self, args: Dict) -> str:
        """Displays a help message with available commands."""
        help_path = "help.md"
        try:
            with open(help_path, "r", encoding="utf-8") as f:
                content = f.read()
            return f"OK. Here is the help guide:\n\n{content}"
        except Exception as e:
            return f"Error: Could not read help file: {e}"

    async def _tool_find_training_runs(self, args: Dict) -> str:
        """
        Searches for past training runs stored in the database.
        - min_score: Minimum max_score a run must have achieved. (Optional)
        - preset_name: Partial name of a preset to filter by. (Optional)
        """
        min_score_str = args.get("min_score")
        preset_name = args.get("preset_name")

        try:
            min_score = float(min_score_str) if min_score_str else None
        except ValueError:
            return "Error: 'min_score' must be a number."

        runs = self.view_model.metadata_manager.find_training_runs(
            min_score=min_score,
            preset_name=preset_name,
        )

        if not runs:
            return "OK. No training runs found matching your criteria."

        report = (
            f"OK. Found {len(runs)} matching runs:\n\n"
            "| Run ID | Max Score | Preset Name |\n"
            "|---|---|---|\n"
        )
        for run in runs:
            run_id = run.get("run_id", "N/A")
            # FIXED: Safe handling of None values
            max_s = float(run.get("max_score") or 0.0)
            preset = run.get("preset_name", "N/A")
            report += f"| `{run_id}` | {max_s:.2f} | {preset} |\n"

        return report

    async def _tool_get_run_details(self, args: Dict) -> str:
        """
        Retrieves an advanced RLAnalyzer diagnostic report for a specific training run.
        - run_id: The full ID of the run to analyze.
        """
        run_id = args.get("run_id")
        if not run_id:
            return "Error: 'run_id' is required."

        output_path = self._get_run_output_path(run_id)
        if not output_path or not os.path.isdir(output_path):
            return f"Error: Directory for run '{run_id}' not found."

        try:
            with open(os.path.join(output_path, "summary_final.json"), "r") as f:
                summary = json.load(f)
            with open(os.path.join(output_path, "run_config_resolved.json"), "r") as f:
                config = json.load(f)

            results = summary.get("results_summary", {})
            agent_cfg_block = config.get("agent", {})
            agent_hps = agent_cfg_block.get("hyperparameters", {})
            env_cfg = config.get("game_setup", {})
            trainer_cfg = config.get("training", {})

            term_counts = results.get("termination_counts", {})
            total_eps = sum(term_counts.values()) or 1
            term_str = ", ".join(
                f"{k}: {(v/total_eps)*100:.0f}%"
                for k, v in sorted(term_counts.items(), key=lambda x: -x[1])
            )

            # RLAnalyzer Engine Calculations
            intervals = summary.get("interval_summaries",[])
            plateau_detected = False
            plateau_length = 0
            score_variance = 0.0
            trend = "unknown"

            if len(intervals) >= 2:
                scores =[float(i.get("avg_score") or 0.0) for i in intervals]
                first_avg = scores[0]
                last_avg = scores[-1]
                delta = last_avg - first_avg
                trend = "improving" if delta > 0.5 else ("plateaued" if abs(delta) < 0.5 else "declining")

                # Variance calculation
                mean_score = sum(scores) / len(scores)
                score_variance = sum((x - mean_score) ** 2 for x in scores) / len(scores)

                # Plateau detection (V4 logic)
                if len(scores) >= 4:
                    recent_scores = scores[-4:]
                    changes = [abs(recent_scores[i] - recent_scores[i-1]) for i in range(1, 4)]
                    if all(c < 1.0 for c in changes):
                        plateau_detected = True
                        plateau_length = trainer_cfg.get("summary_log_interval_episodes", 100) * 3

            report = f"OK. RLAnalyzer Diagnostic Report for run `{run_id}`:\n\n"
            report += "**1. Overall Performance:**\n"
            report += f"- Max Score: {float(results.get('overall_max_score') or 0.0):.2f}\n"
            report += f"- Final Average Score: {float(results.get('overall_avg_score') or 0.0):.2f}\n"
            report += f"- Total Env Steps: {int(results.get('total_env_steps') or 0):,}\n\n"

            report += "**2. Learning Dynamics:**\n"
            report += f"- Learning Trend: {trend.upper()}\n"
            report += f"- Score Variance (across intervals): {score_variance:.2f}\n"
            if plateau_detected:
                report += f"- Plateau Warning: Score has flatlined for the last {plateau_length} episodes.\n"
            else:
                report += f"- Plateau Status: No significant recent plateaus detected.\n"
            report += "\n"

            report += "**3. Termination Distribution:**\n"
            report += f"- {term_str}\n\n"

            report += "**4. Key Hyperparameters:**\n"
            report += f"- Algorithm: `{agent_cfg_block.get('algorithm', 'N/A')}`\n"
            report += f"- Architecture: `{agent_cfg_block.get('network', 'N/A')}`\n"
            report += f"- Learning Rate: `{agent_hps.get('learning_rate', 'N/A')}`\n"
            report += f"- Batch Size: `{trainer_cfg.get('batch_size', 'N/A')}`\n"

            ruleset = env_cfg.get("ruleset_settings", env_cfg.get("ruleset_params", {}))
            report += f"- PBRS Enabled: `{ruleset.get('potential_based_shaping', False)}`\n"

            return report

        except Exception as e:
            return f"Error: Failed to analyze files for run '{run_id}'. Reason: {e}"

    async def _tool_compare_training_runs(self, args: Dict) -> str:
        """
        Provides a side-by-side comparison of two training runs.
        - run_id_A: The full ID of the first run.
        - run_id_B: The full ID of the second run.
        """
        run_id_a, run_id_b = args.get("run_id_A"), args.get("run_id_B")
        if not all([run_id_a, run_id_b]):
            return "Error: 'run_id_A' and 'run_id_B' are required."

        def get_summary(run_id):
            path = self._get_run_output_path(run_id)
            if not path:
                return None
            try:
                with open(os.path.join(path, "summary_final.json"), "r") as f:
                    return json.load(f)
            except:
                return None

        summary_a = get_summary(run_id_a)
        summary_b = get_summary(run_id_b)

        if not summary_a:
            return f"Error: Could not load summary for run A: '{run_id_a}'"
        if not summary_b:
            return f"Error: Could not load summary for run B: '{run_id_b}'"

        res_a = summary_a.get("results_summary", {})
        res_b = summary_b.get("results_summary", {})

        report = (
            f"OK. Comparison between `{run_id_a}` (A) and `{run_id_b}` (B):\n\n"
            "| Metric | Run A | Run B |\n"
            "|---|---|---|\n"
            f"| Max Score | {float(res_a.get('overall_max_score') or 0.0):.2f} | {float(res_b.get('overall_max_score') or 0.0):.2f} |\n"
            f"| Final Avg Score | {float(res_a.get('overall_avg_score') or 0.0):.2f} | {float(res_b.get('overall_avg_score') or 0.0):.2f} |\n"
            f"| Total Env Steps | {int(res_a.get('total_env_steps') or 0):,} | {int(res_b.get('total_env_steps') or 0):,} |\n"
        )

        for label, res in[("A", res_a), ("B", res_b)]:
            tc = res.get("termination_counts", {})
            total = sum(tc.values()) or 1
            top = sorted(tc.items(), key=lambda x: -x[1])[:2]
            top_str = ", ".join(f"{k}: {(v/total)*100:.0f}%" for k, v in top)
            report += f"\nRun {label} terminations: {top_str}"

        return report

    async def _tool_analyze_preset_performance_trend(self, args: Dict) -> str:
        """
        Analyzes all runs for a specific preset and reports the performance trend over time.
        - preset_name: The exact name of the preset to analyze.
        """
        preset_name = args.get("preset_name")
        if not preset_name:
            return "Error: 'preset_name' is required."

        runs = self.view_model.metadata_manager.find_training_runs(
            preset_name=preset_name
        )
        if not runs:
            return f"OK. No training runs found for preset '{preset_name}'."

        sorted_runs = sorted(runs, key=lambda r: r.get("timestamp_start", 0))
        report = (
            f"OK. Found {len(sorted_runs)} runs for preset `{preset_name}`. "
            "Performance Trend:\n\n"
            "| Run Date | Max Score | Final Avg Score |\n"
            "|---|---|---|\n"
        )
        for run in sorted_runs:
            ts = run.get("timestamp_start", 0)
            max_s = run.get("max_score", 0)
            avg_s = run.get("avg_score_final", 0)
            date_str = (
                datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts > 0 else "N/A"
            )
            report += f"| {date_str} | {float(max_s or 0.0):.2f} | {float(avg_s or 0.0):.2f} |\n"

        return report

    async def _tool_get_full_run_config(self, args: Dict) -> str:
        """
        Retrieves the full configuration YAML for a specific training run.
        - run_id: The full ID of the run.
        """
        run_id = args.get("run_id")
        path = self._get_run_output_path(run_id)
        if not path or not os.path.isdir(path):
            return f"Error: Output directory not found for '{run_id}'."

        try:
            with open(os.path.join(path, "run_config_resolved.json"), "r") as f:
                config = json.load(f)
            return (
                f"OK. Full configuration for run `{run_id}`:\n"
                f"```yaml\n{yaml.dump(config, indent=2, sort_keys=False)}```"
            )
        except Exception as e:
            return f"Error: Failed to read config: {e}"

    async def _tool_get_run_summary_json(self, args: Dict) -> str:
        """
        Retrieves the raw final summary JSON for a specific training run.
        - run_id: The full ID of the run.
        """
        run_id = args.get("run_id")
        path = self._get_run_output_path(run_id)
        if not path:
            return f"Error: Run '{run_id}' not found."

        try:
            with open(os.path.join(path, "summary_final.json"), "r") as f:
                summary = json.load(f)
            return (
                f"OK. Full final summary for run `{run_id}`:\n"
                f"```json\n{json.dumps(summary, indent=2)}```"
            )
        except Exception as e:
            return f"Error: Failed to read summary: {e}"

    async def _tool_update_parameter(self, args: Dict) -> str:
        """
        Updates a single configuration parameter using its full dot-path.
        - path: The full dot-separated path to the parameter.
        - value: The new value.
        """
        path, value_str = args.get("path"), args.get("value")
        if path is None or value_str is None:
            return "Error: 'path' and 'value' are required."

        valid_paths = self._get_all_valid_paths(self.view_model.live_config_dict)

        if path not in valid_paths:
            if "." not in path:
                found_paths = [p for p in valid_paths if p.endswith(f".{path}")]
                if len(found_paths) == 1:
                    path = found_paths[0]
                elif len(found_paths) > 1:
                    return f"Error: Ambiguous parameter '{path}'. Found: {', '.join(found_paths)}."
                else:
                    return f"Error: Parameter '{path}' does not exist."

        original_value = self.view_model.get_parameter(path)
        final_value = value_str
        try:
            if isinstance(original_value, bool):
                final_value = str(value_str).lower() in ["true", "1", "yes"]
            elif isinstance(original_value, float):
                final_value = float(value_str)
            elif isinstance(original_value, int):
                final_value = int(value_str)
        except:
            pass

        success = self.view_model.update_parameter(path, final_value)
        if success:
            self.app.post_message(ConfigChanged(is_full_refresh=False, source="autopilot"))
            return f"OK. Parameter '{path}' updated to {final_value}."
        else:
            return f"Error updating parameter: {self.view_model.last_error}"

    async def _tool_update_multiple_parameters(self, args: Dict) -> str:
        """
        Updates a batch of parameters in a single action.
        - updates: A list of objects each with a 'path' and 'value' key.
        """
        updates = args.get("updates")
        if not isinstance(updates, list):
            return "Error: 'updates' must be a list."

        updated_params = []
        valid_paths = self._get_all_valid_paths(self.view_model.live_config_dict)

        for update_item in updates:
            path, value_str = update_item.get("path"), update_item.get("value")
            if path is None or value_str is None: continue

            resolved_path = path
            if resolved_path not in valid_paths:
                found_paths = [p for p in valid_paths if p.endswith(f".{path}")]
                if len(found_paths) == 1: resolved_path = found_paths[0]
                else: continue

            original_value = self.view_model.get_parameter(resolved_path)
            final_value = value_str
            try:
                if isinstance(original_value, bool): final_value = str(value_str).lower() in ["true", "1"]
                elif isinstance(original_value, float): final_value = float(value_str)
                elif isinstance(original_value, int): final_value = int(value_str)
            except: pass

            if self.view_model.update_parameter(resolved_path, final_value):
                updated_params.append(f"'{resolved_path}' to {final_value}")

        if not updated_params:
            return "Error: No valid parameters were updated."

        self.app.post_message(ConfigChanged(is_full_refresh=False, source="autopilot"))
        return f"OK. Updated: {'; '.join(updated_params)}."

    async def _tool_update_live_hyperparameter(self, args: Dict) -> str:
        """
        Updates a hyperparameter dynamically while the training process is running.
        - target: The parameter ('learning_rate', 'epsilon', or 'total_episodes').
        - value: The new numerical value.
        """
        target = args.get("target")
        value = args.get("value")
        if not self.app.process_manager.is_running():
            return "Error: No training process is active."

        try:
            val = float(value)
            # Route episode changes to the specific set_episodes command
            if target in["total_episodes", "num_episodes", "episodes"]:
                self.app.send_ipc_command({"command": "set_episodes", "value": int(val)})
                return f"OK. Sent IPC command to update live '{target}' to {int(val)}."
            else:
                # Route standard hyperparameters
                self.app.send_ipc_command({"command": "update_live_hyperparameter", "target": target, "value": val})
                return f"OK. Sent IPC command to update live '{target}' to {val}."
        except Exception as e:
            return f"Error updating live parameter: Invalid value. {e}"

    async def _tool_find_presets(self, args: Dict) -> str:
        """Searches for presets by name or description."""
        query = args.get("search_query", "%")
        presets = self.view_model.metadata_manager.find_presets(query, game=self.app.game_name)
        if not presets: return "OK. No presets found."

        response = f"OK. Found {len(presets)} presets matching '{query}':\n\n"
        for p in presets:
            response += f"- **Name:** `{p['name']}` | Description: {p.get('description', 'N/A')}\n"
        return response

    async def _tool_save_preset(self, args: Dict) -> str:
        """Saves current configuration as a new user preset."""
        preset_name = args.get("preset_name")
        success, error_msg = self.view_model.save_preset(preset_name, args.get("tags", ""))
        if success:
            self.app.post_message(ConfigChanged(is_full_refresh=True, source="autopilot"))
            return f"OK. Preset '{preset_name}' saved."
        return f"Error: {error_msg}"

    async def _tool_load_preset(self, args: Dict) -> str:
        """Loads a preset by its name."""
        query = args.get("preset_identifier")
        if self.view_model.load_preset(query):
            self.app.post_message(ConfigChanged(is_full_refresh=True, source="autopilot"))
            return f"OK. Loaded preset: '{query}'."
        return f"Error: {self.view_model.last_error}"

    async def _tool_update_grid_size(self, args: Dict) -> str:
        """Updates the environment grid size (e.g., '12x12')."""
        size_str = args.get("size")
        if self.view_model.update_parameter("game_setup.grid_size", size_str):
            self.app.post_message(ConfigChanged(is_full_refresh=False, source="autopilot"))
            return f"OK. Grid size updated to {size_str}."
        return "Error updating grid size."

    async def _tool_list_parameters(self, args: Dict) -> str:
        """Lists all parameters in the current configuration."""
        category = args.get("category")
        params = self.view_model.live_config_dict
        if category: params = params.get(category, f"Category '{category}' not found.")
        return f"OK. Parameters:\n```yaml\n{yaml.dump(params, indent=2, sort_keys=False)}```"

    async def _tool_start_training(self, args: Dict) -> str:
        """Starts the training run with the current configuration."""
        if self.app.process_manager.is_running(): return "Error: Training already running."

        def _launch():
            try:
                from ..tabs.run_setup_tab import RunSetupTab
                self.app.query_one(RunSetupTab)._launch_training()
            except: pass

        self.app.call_later(_launch)
        return "OK. Training triggered."

    async def _tool_stop_training(self, args: Dict) -> str:
        """Stops the active training process gracefully."""
        if not self.app.process_manager.is_running(): return "Error: No training running."
        self.app.send_ipc_command({"command": "request_stop_graceful"})
        return "OK. Graceful stop requested."

    async def _tool_get_status(self, args: Dict) -> str:
        """
        Gets the real-time status of the active training session, including
        behavioral ratios, learning performance, and hardware speed.
        """
        mgr = self.app.process_manager

        if not mgr.is_running():
            return "Status: IDLE. There is no training process currently running."

        # 1. Pull data from the high-speed snapshots
        m = mgr.latest_metrics_snapshot # Dictionary
        s = mgr.latest_status_snapshot   # Dictionary

        # 2. Behavioral Profile (Wall vs Self vs Timeout)
        ratios = mgr.get_termination_ratios()
        ratio_str = "Collecting data..."
        if ratios and any(ratios.values()):
            ratio_str = (
                f"Wall: {ratios['wall']:.1f}%, "
                f"Self: {ratios['self']:.1f}%, "
                f"Timeout: {ratios['timeout']:.1f}%"
            )

        if not m:
            return f"Status: {s.get('status', 'INITIALIZING') if s else 'STARTING'}. Waiting for first episode..."

        # Determine Active Run ID
        active_run = self.app._active_run_name or "Unknown (Not Synced)"
        status_text = s.get('status', 'RUNNING').upper() if s else "RUNNING"
        sps = m.get('steps_per_sec') or mgr._last_steps_per_sec

        report =[
            f"--- REAL-TIME SESSION REPORT (Episode {m.get('episode_current')}) ---",
            f"Active Run ID: {active_run}",
            f"System Status: {status_text}",
            f"Progress: {m.get('episode_current')} / {m.get('episode_total')} episodes",
            f"Behavioral Profile (Last 100): {ratio_str}",
            f"Learning Performance:",
            f"  - Avg Score (100): {m.get('avg_score_100', 0):.2f}",
            f"  - Score Trend (Delta): {m.get('score_delta', 0):+.2f}",
            f"  - Max Score this Run: {m.get('max_score_run', 0):.1f}",
            f"Learning Stability:",
            f"  - Avg Loss: {m.get('avg_loss_100') or 0.0:.4f}",
            f"  - Current Epsilon: {m.get('epsilon', 'N/A')}",
            f"Hardware & Time:",
            f"  - Speed: {sps:.1f} steps/sec",
            f"  - ETA: {m.get('eta_str', 'Calculating...')}",
            f"----------------------------------------------------------",
            f"Note: Snapshot data is real-time from the most recent heartbeat."
        ]

        return "\n".join(report)

    async def _tool_delete_preset(self, args: Dict) -> str:
        """Deletes a user-defined preset."""
        name = args.get("preset_name")
        success, error_msg = self.view_model.delete_preset(name)
        if success:
            self.app.post_message(ConfigChanged(is_full_refresh=True, source="autopilot"))
            return f"OK. Preset deleted."
        return f"Error: {error_msg}"

    async def _tool_load_run_for_continuation(self, args: Dict) -> str:
        """Loads an old run into Fine-Tune Lab."""
        run_id = args.get("run_id")
        path = self._get_run_output_path(run_id)
        if not path: return "Error: Run not found."

        # Pre-flight check for checkpoints
        chkpt_base = os.path.join(path, "checkpoints")
        if not os.path.isdir(chkpt_base) or not os.listdir(chkpt_base):
             return f"Error: Run '{run_id}' exists but has no saved checkpoints and cannot be continued."

        self.app.workspace_service.execute_action("setup_finetune_session", {"run_id": run_id, "path": path})
        return f"OK. Loaded `{run_id}` into Fine-Tune Lab."

    async def _tool_read_scratchpad(self, args: Dict) -> str:
        """Reads your experiment notes."""
        path = os.path.join(self.dynamic_code_dir, "scratchpad.md")
        if not os.path.exists(path): return "Scratchpad is empty."
        with open(path, "r") as f: return f.read()

    async def _tool_write_scratchpad(self, args: Dict) -> str:
        """Overwrites the experiment scratchpad."""
        path = os.path.join(self.dynamic_code_dir, "scratchpad.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f: f.write(args.get("content", ""))
        return "OK. Scratchpad updated."

    async def _tool_start_autonomous_experiment_loop(self, args: Dict) -> str:
        """Starts an autonomous loop for multiple runs."""
        try:
            self.experiments_remaining = int(args.get("num_experiments", 1))
            self.experiment_goal = args.get("goal", "")
            self.autonomous_loop_active = True
            return f"OK. Autonomous loop active for {self.experiments_remaining} runs."
        except:
            return "Error: Invalid experiment count."

    async def _tool_get_system_prompt(self, args: Dict) -> str:
        """Retrieves your active system prompt."""
        return f"Current Prompt:\n{self._toolset_system_prompt}"

    async def _tool_update_system_prompt(self, args: Dict) -> str:
        """Updates your own system prompt dynamically."""
        self._toolset_system_prompt = args.get("new_prompt")
        self.app.notify("LLM updated its own System Prompt.")
        return "OK. Prompt updated."


    async def _tool_read_event_log(self, args: Dict) -> str:
        """
        Reads the recent application event log.
        Use this to see if the user changed settings, started/stopped runs, or if errors occurred.
        - limit: Number of recent lines to read (optional, default 20).
        """
        try:
            # Convert user input to number safely
            limit = int(args.get("limit", 20))
        except:
            limit = 20

        events = self.app.get_event_log_history(limit=limit)

        if not events or len(events) == 0:
            return "The event log is currently empty."

        return "--- RECENT SYSTEM EVENTS ---\n" + "\n".join(events)

    async def _tool_open_external_plotter(self, args: Dict) -> str:
        """
        Opens the high-performance external Qt plotting window.
        Use this if the user wants better visualization or high-frequency updates.
        """
        def _trigger():
            self.app.action_launch_external_plotter()

        self.app.call_later(_trigger)
        return "OK. External plotter launch command sent."
