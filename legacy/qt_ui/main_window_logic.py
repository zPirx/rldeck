# qt_ui/main_window_logic.py

import yaml
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import time
import collections

from PyQt6.QtCore import QObject, pyqtSlot, QThread, pyqtSignal
from PyQt6.QtWidgets import QFileDialog

from qt_ui.main_window import MainWindow
from qt_ui.process_manager import ProcessManager
from qt_ui.preset_manager import PresetManager
from qt_ui.llm_manager import LLMManager

# --- Core Backend Imports for Arena ---
from src.utils.agent_loader import load_agent_package, AgentLoaderError
from src.models.model_factory import ModelFactory
from src.engine.environments.snake.multi_snake_env import MultiSnakeEnv
from src.engine.environments.snake.snake_renderer import PygameSnakeRenderer
from src.engine.environments.snake.snake_human_input import map_key_events_to_snake_actions
from src.evaluation.arena_runner import ArenaRunner
from src.players.ai_player import AIPlayer
from src.players.random_player import RandomPlayer
from src.players.human_player import HumanPlayer
from src.core.base_player import BasePlayer


class ArenaWorker(QThread):
    """Worker thread to run the ArenaRunner without freezing the UI."""
    match_finished = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(self, arena_runner: ArenaRunner):
        super().__init__()
        self.arena_runner = arena_runner
        self._is_running = True

    def run(self):
        try:
            # The run method is blocking, so it's executed here in the thread
            results = self.arena_runner.run()
            if self._is_running:
                self.match_finished.emit(results)
        except Exception as e:
            if self._is_running:
                self.error_occurred.emit(str(e))

    def stop(self):
        """Safely stops the thread and the runner."""
        self._is_running = False
        if self.arena_runner and hasattr(self.arena_runner, 'renderer') and self.arena_runner.renderer:
            # A mechanism to interrupt the blocking renderer/game loop
            if hasattr(self.arena_runner.renderer, 'post_quit_event'):
                 self.arena_runner.renderer.post_quit_event()
        self.terminate() # As a last resort, terminate the thread


class MainWindowLogic(QObject):
    """
    The Controller for the main application window.
    Connects UI signals to backend services and manages application state.
    """
    def __init__(self, main_window: MainWindow, base_path: str):
        super().__init__()
        self.view = main_window
        self.base_path = Path(base_path)
        self.ui_config_path = self.base_path / "workspace" / "user_data" / "ui_config.json"

        # --- Application State ---
        self.live_config: Dict[str, Any] = {}
        self.current_preset_path: Optional[str] = None
        self.ui_settings: Dict[str, Any] = {}
        self.plottable_metrics: set = set()
        self.start_time: Optional[float] = None

        # --- Arena-specific State ---
        self.arena_agents: List[Optional[Dict[str, Any]]] = [None, None]
        self.arena_worker: Optional[ArenaWorker] = None
        self.human_input_queue = collections.deque(maxlen=10)

        # --- Load initial settings ---
        self._load_ui_settings()

        # --- Initialize Services & Managers ---
        self.process_manager = ProcessManager(base_path=str(self.base_path))
        self.preset_manager = PresetManager(base_path=str(self.base_path))
        self.llm_manager = LLMManager(server_url=self.ui_settings.get("llm_endpoint", "http://localhost:8080/completion"))
        self.model_factory = ModelFactory()

        self.llm_tools = [
            self.tool_load_preset,
            self.tool_update_parameter,
            self.tool_start_training,
        ]

        # --- Initial UI Population ---
        self.populate_preset_view()
        self.view.live_session_tab.reset_view()
        self.view.settings_tab.set_settings(self.ui_settings)

        # --- Connect all signals to slots ---
        self._connect_signals()

    def _connect_signals(self):
        """Helper method to centralize all signal-slot connections."""
        # Process Manager signals
        self.process_manager.new_log_line.connect(self.on_new_log_line)
        self.process_manager.new_metric_data.connect(self.on_new_metric_data)
        self.process_manager.process_finished.connect(self.on_process_finished)

        # Main Window signals
        self.view.closing.connect(self._save_ui_settings)

        # Run Setup Tab signals
        self.view.run_setup_tab.preset_selected.connect(self.on_preset_selected)
        self.view.run_setup_tab.launch_training_requested.connect(self.launch_training)
        self.view.run_setup_tab.episodes_changed.connect(self.on_episodes_changed)
        self.view.run_setup_tab.log_interval_changed.connect(self.on_log_interval_changed)
        self.view.run_setup_tab.video_interval_changed.connect(self.on_video_interval_changed)
        self.view.run_setup_tab.only_save_final_changed.connect(self.on_only_save_final_changed)

        # Live Session Tab signals
        self.view.live_session_tab.stop_requested.connect(self.process_manager.stop_process)
        self.view.live_session_tab.plot_visibility_changed.connect(self.on_plot_visibility_changed)

        # LLM Co-pilot Tab signals
        self.view.llm_copilot_tab.prompt_submitted.connect(self.on_llm_prompt_submitted)

        # Arena Tab signals
        self.view.arena_tab.load_agent_requested.connect(self.on_load_agent_requested)
        self.view.arena_tab.start_match_requested.connect(self.on_start_match_requested)
        self.view.arena_tab.stop_match_requested.connect(self.on_stop_match)
        self.view.arena_tab.game_render_widget.key_pressed.connect(self.on_human_key_press)

        # Settings Tab signals
        self.view.settings_tab.settings_saved.connect(self._save_ui_settings)

    def _load_ui_settings(self):
        """Loads UI settings from ui_config.json if it exists."""
        Path(self.ui_config_path).parent.mkdir(parents=True, exist_ok=True)
        if self.ui_config_path.exists():
            try:
                with open(self.ui_config_path, 'r') as f:
                    self.ui_settings = json.load(f)
            except (json.JSONDecodeError, IOError):
                self.ui_settings = {} # Reset on error
        else:
            self.ui_settings = {}

    @pyqtSlot()
    def _save_ui_settings(self):
        """Saves UI settings to ui_config.json."""
        self.ui_settings['expanded_presets'] = self.view.run_setup_tab.get_expanded_items()

        plot_visibility = {name: checkbox.isChecked() for name, checkbox in self.view.live_session_tab.plot_checkboxes.items()}
        self.ui_settings['plot_visibility'] = plot_visibility

        llm_settings = self.view.settings_tab.get_settings()
        self.ui_settings.update(llm_settings)

        with open(self.ui_config_path, 'w') as f:
            json.dump(self.ui_settings, f, indent=2)
        print("UI settings saved.")
        self.llm_manager.connector.server_url = self.ui_settings.get("llm_endpoint", "")

    def populate_preset_view(self):
        """Gets presets from the manager and tells the view to display them."""
        presets = self.preset_manager.discover_presets()
        self.view.run_setup_tab.populate_presets(presets)
        expanded_paths = self.ui_settings.get('expanded_presets', [])
        self.view.run_setup_tab.set_expanded_items(expanded_paths)

    def _update_live_preview(self):
        """Converts the live_config to YAML and updates the view and controls."""
        if self.live_config:
            try:
                yaml_str = yaml.dump(self.live_config, indent=2, sort_keys=False)
                self.view.run_setup_tab.update_live_preview(yaml_str)

                trainer_config = self.live_config.get('trainer_config', {})
                self.view.run_setup_tab.set_episodes(trainer_config.get('num_episodes', 1000))
                self.view.run_setup_tab.set_log_interval(trainer_config.get('summary_log_interval_episodes', 50))
                self.view.run_setup_tab.set_video_interval(trainer_config.get('video_save_interval_episodes', 0))

            except Exception as e:
                self.view.run_setup_tab.update_live_preview(f"Error generating YAML: {e}")

    # --- SLOTS FOR RUN SETUP ---
    @pyqtSlot(str)
    def on_preset_selected(self, path: str):
        """Handles a preset being selected in the UI."""
        try:
            self.live_config = self.preset_manager.load_preset(path)
            self.current_preset_path = path
            self._update_live_preview()
        except Exception as e:
            self.view.run_setup_tab.update_live_preview(f"Error loading preset: {e}")

    @pyqtSlot(int)
    def on_episodes_changed(self, value: int):
        if self.live_config:
            self.live_config.setdefault('trainer_config', {})['num_episodes'] = value
            self._update_live_preview()

    @pyqtSlot(int)
    def on_log_interval_changed(self, value: int):
        if self.live_config:
            self.live_config.setdefault('trainer_config', {})['summary_log_interval_episodes'] = value
            self._update_live_preview()

    @pyqtSlot(int)
    def on_video_interval_changed(self, value: int):
        if self.live_config:
            self.live_config.setdefault('trainer_config', {})['video_save_interval_episodes'] = value
            self._update_live_preview()

    @pyqtSlot(bool)
    def on_only_save_final_changed(self, checked: bool):
        if not self.live_config: return
        self.live_config.setdefault('trainer_config', {})
        max_episodes = self.live_config['trainer_config'].get('num_episodes', 1000)

        if checked:
            high_val = max_episodes + 1
            self.live_config['trainer_config']['summary_log_interval_episodes'] = high_val
            self.live_config['trainer_config']['video_save_interval_episodes'] = high_val
        else:
            self.live_config['trainer_config']['summary_log_interval_episodes'] = 50
            self.live_config['trainer_config']['video_save_interval_episodes'] = 0
        self._update_live_preview()

    def launch_training(self):
        """Saves the live config to a temp file and starts the training process."""
        if not self.live_config: return

        self.plottable_metrics.clear()
        self.view.live_session_tab.reset_view()
        self.start_time = time.time()

        temp_dir = self.base_path / "workspace" / "presets" / "_temp"
        temp_dir.mkdir(exist_ok=True, parents=True)
        temp_file_path = temp_dir / "temp_run_config.yaml"

        try:
            with open(temp_file_path, 'w') as f:
                yaml.dump(self.live_config, f, sort_keys=False)

            self.process_manager.start_training(str(temp_file_path))
            self.view.tabs.setCurrentWidget(self.view.live_session_tab)
        except Exception as e:
            self.view.llm_copilot_tab.add_message("System", f"Error launching training: {e}")

    # --- ARENA METHODS ---
    @pyqtSlot(int)
    def on_load_agent_requested(self, player_num: int):
        agent_idx = player_num - 1
        start_dir = str(self.base_path / "output")
        dir_path = QFileDialog.getExistingDirectory(self.view, f"Select Agent {player_num} Package Directory", start_dir)
        if not dir_path: return

        try:
            agents, extractors, env_params = load_agent_package(dir_path, self.model_factory)
            self.arena_agents[agent_idx] = {
                "agent": agents[0],
                "extractor": extractors[0],
                "env_params": env_params
            }
            self.view.arena_tab.set_agent_info(player_num, dir_path)
            self.view.arena_tab.results_view.append(f"Player {player_num}: Agent loaded successfully.")
        except AgentLoaderError as e:
            self.view.arena_tab.results_view.append(f"<font color='red'>Error loading Agent {player_num}: {e}</font>")
            self.arena_agents[agent_idx] = None

    @pyqtSlot(int)
    def on_start_match_requested(self, num_games: int):
        self.view.arena_tab.set_results_text("Setting up match...")
        self.human_input_queue.clear()

        player_setups = self.view.arena_tab.get_player_setup()
        players: List[BasePlayer] = []

        try:
            for i in range(2):
                setup = player_setups[i]
                if setup["type"] == "AI Agent":
                    if self.arena_agents[i] is None:
                        raise ValueError(f"Player {i+1} is set to 'AI Agent' but no agent has been loaded.")
                    player = AIPlayer(
                        player_id=i,
                        agent=self.arena_agents[i]["agent"],
                        feature_extractor=self.arena_agents[i]["extractor"]
                    )
                    player.set_train_mode(False)
                    players.append(player)
                elif setup["type"] == "Human Player":
                    player = HumanPlayer(
                        player_id=i,
                        game_name="snake",
                        input_event_queue=self.human_input_queue,
                        action_mapper_func=map_key_events_to_snake_actions
                    )
                    players.append(player)
                elif setup["type"] == "Random Baseline":
                    dummy_action_space = type('DummySpace', (), {'n': 3})()
                    players.append(RandomPlayer(player_id=i, action_space_for_player=dummy_action_space))

            env_config = {"grid_w": 16, "grid_h": 16}
            env = MultiSnakeEnv(env_config)
            renderer = PygameSnakeRenderer(env, {"grid_w": 16, "grid_h": 16, "block_size": 24, "is_marl": True})

            arena_runner = ArenaRunner(environment=env, players=players, num_games=num_games, renderer=renderer)

            self.arena_worker = ArenaWorker(arena_runner)
            self.arena_worker.match_finished.connect(self.on_match_finished)
            self.arena_worker.error_occurred.connect(self.on_match_error)

            self.view.arena_tab.set_match_running(True)
            self.view.arena_tab.results_view.append(f"<b>Starting {num_games}-game series...</b>")
            self.arena_worker.start()

        except Exception as e:
            self.view.arena_tab.set_results_text(f"<b>Error setting up match:</b><br>{e}")

    @pyqtSlot(object)
    def on_human_key_press(self, event):
        """Appends pygame key events to a queue for the HumanPlayer."""
        self.human_input_queue.append(event)

    @pyqtSlot()
    def on_stop_match(self):
        if self.arena_worker and self.arena_worker.isRunning():
            self.arena_worker.stop()
            self.arena_worker.wait()
            self.view.arena_tab.results_view.append("<br><i>Match series was manually stopped.</i>")
            self.view.arena_tab.set_match_running(False)
            self.arena_worker = None

    @pyqtSlot(dict)
    def on_match_finished(self, results: dict):
        stats = results.get('player_stats', [])
        p1 = stats[0] if len(stats) > 0 else {}
        p2 = stats[1] if len(stats) > 1 else {}
        html = f"""
        <h3>Match Series Complete!</h3>
        <p><b>Total Games:</b> {results.get('games_played', 0)} | <b>Draws:</b> {results.get('draws', 0)}</p><hr>
        <h4>Player 1 ({p1.get('player_class', 'N/A')})</h4>
        <ul><li><b>Wins:</b> {p1.get('wins', 0)} ({p1.get('win_rate_percent', 0)}%)</li>
            <li><b>Max Score:</b> {p1.get('max_score', 0)}</li>
            <li><b>Average Score:</b> {p1.get('average_score', 0)}</li></ul><hr>
        <h4>Player 2 ({p2.get('player_class', 'N/A')})</h4>
        <ul><li><b>Wins:</b> {p2.get('wins', 0)} ({p2.get('win_rate_percent', 0)}%)</li>
            <li><b>Max Score:</b> {p2.get('max_score', 0)}</li>
            <li><b>Average Score:</b> {p2.get('average_score', 0)}</li></ul>
        """
        self.view.arena_tab.set_results_text(html)
        self.view.arena_tab.set_match_running(False)
        self.arena_worker = None

    @pyqtSlot(str)
    def on_match_error(self, error_message: str):
        self.view.arena_tab.set_results_text(f"<b>An error occurred during the match:</b><br>{error_message}")
        self.view.arena_tab.set_match_running(False)
        self.arena_worker = None

    # --- LLM CO-PILOT METHODS ---
    @pyqtSlot(str)
    def on_llm_prompt_submitted(self, prompt: str):
        self.view.llm_copilot_tab.add_message("System", "Thinking...")
        action = self.llm_manager.get_llm_action(prompt, self.llm_tools)

        if action.get("tool_name") == "error":
            self.view.llm_copilot_tab.add_message("System", f"Error: {action['arguments']['message']}")
            return

        tool_name = action.get("tool_name")
        arguments = action.get("arguments", {})

        tool_method = next((t for t in self.llm_tools if t.__name__ == tool_name), None)

        if tool_method:
            try:
                result = tool_method(**arguments)
                self.view.llm_copilot_tab.add_message("System", result)
            except Exception as e:
                self.view.llm_copilot_tab.add_message("System", f"Error executing tool '{tool_name}': {e}")
        else:
            self.view.llm_copilot_tab.add_message("System", f"Error: Tool '{tool_name}' not found.")

    # --- LLM TOOLS ---
    def tool_load_preset(self, preset_name: str) -> str:
        """Loads a preset configuration file. Use this to start a new configuration."""
        all_presets = self.preset_manager.discover_presets()
        path = None
        for category in all_presets.values():
            for name, p in category.items():
                if name == preset_name: path = p; break
            if path: break

        if path: self.on_preset_selected(path); return f"OK. Preset '{preset_name}' loaded."
        else: return f"Error: Preset '{preset_name}' not found."

    def tool_update_parameter(self, path: str, value: Any) -> str:
        """Updates a single parameter in the current configuration. Path is dot-separated, e.g., 'trainer_config.batch_size'."""
        if not self.live_config: return "Error: No configuration loaded."
        keys = path.split('.'); d = self.live_config
        for key in keys[:-1]: d = d.setdefault(key, {})
        d[keys[-1]] = value
        self._update_live_preview()
        return f"OK. Parameter '{path}' updated to {value}."

    def tool_start_training(self) -> str:
        """Starts the training run with the current configuration."""
        self.launch_training()
        return "OK. Training has been started."

    # --- SERVICE SLOTS ---
    @pyqtSlot(str)
    def on_new_log_line(self, line: str):
        """Handles new log lines from the backend process."""
        self.view.live_session_tab.add_log_line(line)

    @pyqtSlot(dict)
    def on_new_metric_data(self, data: dict):
        """Handles new metric data from the backend process."""
        for key, value in data.items():
            self.view.live_session_tab.update_kpi(key, value)

        if 'high_score' in data:
            self.view.live_session_tab.update_kpi("high_score", data['high_score'])

        if 'episode' in data:
            new_plottable_metrics = {k for k, v in data.items() if isinstance(v, (int, float)) and k != 'episode'}
            if new_plottable_metrics - self.plottable_metrics:
                self.plottable_metrics.update(new_plottable_metrics)
                self.view.live_session_tab.update_plot_controls(sorted(list(self.plottable_metrics)))
                plot_visibility = self.ui_settings.get('plot_visibility', {})
                for name, checkbox in self.view.live_session_tab.plot_checkboxes.items():
                    if name in plot_visibility:
                        checkbox.setChecked(plot_visibility[name])

            for metric in self.plottable_metrics:
                if metric in data:
                    self.view.live_session_tab.plot_widget.update_series(metric, data['episode'], data[metric])

        if 'episode' in data and 'total_episodes' in data:
            self.view.live_session_tab.update_progress(data['episode'], data['total_episodes'])

        if self.start_time and 'episode' in data and 'total_episodes' in data and data['total_episodes'] > 0:
            elapsed = time.time() - self.start_time
            self.view.live_session_tab.update_kpi("elapsed_time", self._format_time(elapsed))
            if data['episode'] > 0:
                est_total = (elapsed / data['episode']) * data['total_episodes']
                self.view.live_session_tab.update_kpi("remaining_time", self._format_time(max(0, est_total - elapsed)))
            else:
                self.view.live_session_tab.update_kpi("remaining_time", "N/A")

    def _format_time(self, seconds: float) -> str:
        """Helper to format seconds into Hh Mm Ss string."""
        if seconds < 0: return "N/A"
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        if h > 0: return f"{h}h {m}m {s}s"
        if m > 0: return f"{m}m {s}s"
        return f"{s}s"

    @pyqtSlot(str, bool)
    def on_plot_visibility_changed(self, metric_name: str, visible: bool):
        """Handles a plot series visibility change request from the UI."""
        self.view.live_session_tab.plot_widget.set_series_visibility(metric_name, visible)
        if 'plot_visibility' not in self.ui_settings: self.ui_settings['plot_visibility'] = {}
        self.ui_settings['plot_visibility'][metric_name] = visible

    @pyqtSlot(int)
    def on_process_finished(self, exit_code: int):
        """Handles the backend process finishing."""
        self.view.live_session_tab.add_log_line(f"\n--- PROCESS FINISHED (Exit Code: {exit_code}) ---")
        self.start_time = None
