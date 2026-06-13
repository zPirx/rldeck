# apps/tui/tabs/arena_tab.py
import numpy as np
import os
import time
import asyncio
import shutil
from datetime import datetime
from typing import Dict, Any, List, Tuple, Union, Optional
from collections import deque

from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import Button, Static, Select, RichLog, Input
from textual.message import Message
from textual.binding import Binding
from textual.css.query import NoMatches
from textual.reactive import reactive
from textual import on, events
from textual.worker import Worker, WorkerState

from .arena.match_setup import MatchSetup
from .arena.match_dashboard import MatchDashboard
from .arena.live_view import LiveView
from .arena.player_setup import PlayerSetupWidget
from .arena.player_type_selector import PlayerTypeSelector
from ..widgets.image_view_widget import ImageViewWidget
from ..ui.messages import MetricUpdate, RunsDataChanged
from .settings_tab import SettingsTab
from src.utils.video_utils import save_video

class ArenaTab(Static):
    BINDINGS =[Binding("ctrl+j", "copy_match_log", "Copy Match Log")]

    class StartMatch(Message):
        def __init__(self, **kwargs):
            super().__init__()
            self.match_params = kwargs

    class StopMatch(Message): pass

    view_mode = reactive("setup")
    is_match_running = reactive(False)
    is_playback_mode = reactive(False)

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.players: List[Dict[str, Any]] =[
            {"type": "ai", "agent_path": None},
            {"type": "ai", "agent_path": None}
        ]
        self.last_match_config: Optional[Dict[str, Any]] = None
        self.latest_video_path: Optional[str] = None
        self.time_of_last_highscore = 0.0
        self.highscore_episode = 0
        self.best_score_run = -float('inf')
        self.human_input_queue = deque(maxlen=10)

    def compose(self) -> ComposeResult:
        with Vertical(id="arena-main-container"):
            yield MatchSetup(id="arena_match_setup")
            yield LiveView(id="arena_live_view")
            yield MatchDashboard(id="arena_match_dashboard")
            with Horizontal(id="arena-controls-bar"):
                yield Button("Start Match", id="start_stop_match_btn", variant="success")
                yield Button("Save Video", id="save_video_btn", variant="warning", disabled=True)
                yield Button("Watch Live Training", id="watch_live_training_btn", variant="primary")

    def watch_view_mode(self, new_mode: str):
        self.query_one("#arena_match_setup").display = (new_mode == "setup")
        self.query_one("#arena_live_view").display = (new_mode == "live")
        self.query_one(MatchDashboard).set_class(new_mode == "live", "full-width")
        self.query_one("#live-training-kpi-bar").display = self.is_playback_mode

    def watch_is_match_running(self, is_running: bool):
        start_stop_btn = self.query_one("#start_stop_match_btn")
        start_stop_btn.label = "Stop Match" if is_running else "Start Match"
        start_stop_btn.variant = "error" if is_running else "success"

        self.query_one(MatchSetup).disabled = is_running
        self.query_one("#watch_live_training_btn").disabled = is_running

        can_save_match = not is_running and bool(self.app.arena_service.last_completed_game_frames)
        self.query_one("#save_video_btn").disabled = not (can_save_match or self.is_playback_mode)

    async def watch_is_playback_mode(self, is_playback: bool):
        watch_button = self.query_one("#watch_live_training_btn")
        watch_button.label = "Exit Live View" if is_playback else "Watch Live Training"
        watch_button.variant = "error" if is_playback else "primary"
        self.query_one("#start_stop_match_btn").disabled = is_playback

        can_save_playback = is_playback and bool(self.latest_video_path)
        self.query_one("#save_video_btn").disabled = not can_save_playback

        if is_playback:
            self.view_mode = "live"
            self.query_one(MatchDashboard).clear()
            self.time_of_last_highscore = 0; self.highscore_episode = 0; self.best_score_run = -float('inf')

            if not self.latest_video_path:
                import glob
                temp_dir = os.path.abspath("data/temp")
                videos = glob.glob(os.path.join(temp_dir, "live_view_*.mp4"))
                if videos:
                    self.latest_video_path = max(videos, key=os.path.getmtime)

            if self.latest_video_path:
                self.start_video_playback(self.latest_video_path)
                self.query_one(MatchDashboard).add_log_line(f"[dim]Playback started: {os.path.basename(self.latest_video_path)}[/dim]")
            else:
                self.query_one(MatchDashboard).add_log_line("[dim]Switched to live playback mode. Waiting for new high-score video...[/dim]")
        else:
            self.stop_video_playback()
            if not self.is_match_running:
                self.view_mode = "setup"

        # FIX: Directly await the renderer swap within the watcher to prevent UI state race conditions.
        await self._switch_renderer(target_mode=is_playback)

    async def on_mount(self) -> None:
        self.view_mode = "setup"
        self.refresh_agent_lists()
        self._load_setup_settings()
        await self._switch_renderer(self.is_playback_mode)

    def on_key(self, event: events.Key) -> None:
        if any(p.get("type") == "human" for p in self.players):
            self.human_input_queue.append(event)

    def get_setup_settings(self) -> Dict[str, Any]:
        self._update_internal_players()
        return {
            "arena_players": self.players,
            "arena_num_games": self.query_one("#num_games_input").value,
            "arena_grid_size": self.query_one("#arena_grid_size_select").value,
            "arena_fps": self.query_one("#arena_fps_select").value,
            "arena_match_resolution": self.query_one("#arena_res_select").value,
            "arena_lookahead_depth": int(self.query_one("#arena_depth_input").value or 3),
            "arena_eval_epsilon": float(self.query_one("#arena_eps_input").value or 0.0),
            "arena_match_seed": self.query_one("#arena_seed_input").value,
            "arena_start_delay": int(self.query_one("#arena_delay_input").value or 0),
            "arena_human_dir": self.query_one("#arena_human_dir_select").value,
        }

    def _load_setup_settings(self) -> None:
        settings = self.app.ui_settings
        self.query_one("#num_games_input").value = settings.get("arena_num_games", "5")
        grid_select = self.query_one("#arena_grid_size_select")
        grid_select.value = settings.get("arena_grid_size", "16x16")
        fps_select = self.query_one("#arena_fps_select")
        fps_select.value = settings.get("arena_fps", 30.0)
        try:
            self.query_one("#arena_res_select").value = settings.get("arena_match_resolution", "Auto")
            self.query_one("#arena_depth_input").value = int(settings.get("arena_lookahead_depth", 3))
            self.query_one("#arena_eps_input").value = str(settings.get("arena_eval_epsilon", 0.0))
            self.query_one("#arena_seed_input").value = str(settings.get("arena_match_seed", ""))
            self.query_one("#arena_delay_input").value = str(settings.get("arena_start_delay", 0))
            self.query_one("#arena_human_dir_select").value = settings.get("arena_human_dir", "RIGHT")
        except NoMatches: pass
        self.players = settings.get("arena_players", self.players)

        for i, p_config in enumerate(self.players):
            p_setup = self.query_one(f"#player_setup_{i}", PlayerSetupWidget)
            p_setup.set_config(p_config)
        self._update_lookahead_ux()

    async def on_settings_tab_save_settings_pressed(self, event: SettingsTab.SaveSettingsPressed) -> None:
        await self._switch_renderer(self.is_playback_mode)
        if self.is_match_running and self.last_match_config:
            self.app.notify("Settings saved. Restarting Arena match to apply changes...")
            self.post_message(self.StopMatch())
            await asyncio.sleep(0.5)
            live_settings = self.app.workspace_service.get_live_ui_settings()
            self.last_match_config["renderer_type"] = "ascii" if live_settings.get("arena_renderer_backend") == "ascii" else "image"
            self.last_match_config["style_name"] = live_settings.get("snake_style", "classic")
            self.last_match_config["pulse_effect"] = live_settings.get("pulse_effect", "none")
            self.last_match_config["particle_effect"] = live_settings.get("particle_effect", "none")
            self.last_match_config["resolution"] = live_settings.get("arena_match_resolution", "Auto")
            self.post_message(self.StartMatch(**self.last_match_config))

    @on(Input.Submitted)
    def on_input_submitted(self, event: Input.Submitted):
        event.input.blur()

    @on(Button.Pressed)
    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "start_stop_match_btn":
            if self.is_match_running:
                self.post_message(self.StopMatch())
                self.is_match_running = False
                self.view_mode = "setup"
                self.last_match_config = None
            else:
                self._start_match()
        elif event.button.id == "save_video_btn":
            self._save_live_video()
        elif event.button.id == "watch_live_training_btn":
            # Just toggle the state. The async watcher handles the rest securely.
            self.is_playback_mode = not self.is_playback_mode

    def _save_live_video(self):
        save_dir = "output/arena"
        os.makedirs(save_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        if self.is_playback_mode:
            if not self.latest_video_path or not os.path.exists(self.latest_video_path):
                self.app.notify("No training video available to save.", severity="warning")
                return
            base_name = os.path.basename(self.latest_video_path)
            new_filename = f"saved_training_{timestamp}_{base_name}"
            save_path = os.path.join(save_dir, new_filename)
            try:
                shutil.copy(self.latest_video_path, save_path)
                self.app.notify(f"Video saved to:\n{save_path}", title="Save Complete")
            except Exception as e:
                self.app.notify(f"Error saving video: {e}", severity="error")

        else: # Assumes match just finished
            frames = self.app.arena_service.last_completed_game_frames
            if not frames:
                self.app.notify("No completed game frames available to save.", severity="warning")
                return
            new_filename = f"arena_match_{timestamp}.mp4"
            save_path = os.path.join(save_dir, new_filename)
            try:
                fps = float(self.query_one("#arena_fps_select").value)
                save_video(frames, save_path, fps=fps)
                self.app.notify(f"Match video saved to:\n{save_path}", title="Save Complete")
            except Exception as e:
                self.app.notify(f"Error saving match video: {e}", severity="error")

    def on_player_setup_widget_player_config_changed(self, event: PlayerSetupWidget.PlayerConfigChanged):
        self.players[event.player_id] = event.config
        self._update_lookahead_ux()

    def _update_lookahead_ux(self):
        has_lookahead = any(p.get("type") == "lookahead" for p in self.players)
        has_ai = any(p.get("type") == "ai" for p in self.players)
        try:
            depth_input = self.query_one("#arena_depth_input")
            if has_lookahead:
                depth_input.disabled = False
                depth_input.tooltip = "MCTS Search Depth (Higher = Smarter but slower)"
            else:
                depth_input.disabled = True
                depth_input.value = 1
                depth_input.tooltip = "Select 'AI (Lookahead)' for a player to enable."

            eps_input = self.query_one("#arena_eps_input")
            if has_ai:
                eps_input.disabled = False
                eps_input.tooltip = "Stochasticity (e.g., 0.05) to break infinite mirroring loops."
            else:
                eps_input.disabled = True
                eps_input.tooltip = "Only active if at least one standard \'AI Agent\' is playing."
        except NoMatches:
            pass

    def update_frame(self, frame_data: Union[np.ndarray, Dict[str, Any]]):
        self.query_one(LiveView).update_frame(frame_data)

    def start_video_playback(self, video_path: str):
        try:
            fps = float(self.query_one("#arena_fps_select").value)
            self.query_one(LiveView).start_video_playback(video_path, fps=fps)
        except (NoMatches, ValueError):
            self.query_one(LiveView).start_video_playback(video_path, fps=15.0)

    def stop_video_playback(self):
        try:
            self.query_one(LiveView).stop_video_playback()
        except NoMatches:
            pass

    def update_log(self, line: str):
        dashboard = self.query_one(MatchDashboard)
        dashboard.add_log_line(line)
        if "[bold green]Match Finished![/bold green]" in line or "[bold red]FATAL ERROR" in line:
            self.is_match_running = False
            if not self.is_playback_mode:
                self.view_mode = "setup"
            self.last_match_config = None

    def add_result(self, result: Dict[str, Any]):
        self.query_one(MatchDashboard).add_result_row(result)

    def handle_new_live_video(self, video_path: str) -> None:
        self.latest_video_path = video_path
        if self.is_playback_mode:
            self.start_video_playback(video_path)
            self.query_one(MatchDashboard).add_log_line(f"[dim]New high-score video received. Starting playback...[/dim]")

    def _update_kpi_bar(self, message: MetricUpdate):
        if not self.is_playback_mode: return
        stats = message.payload
        kpi_bar = self.query_one("#live-training-kpi-bar")
        if stats.max_score_run > self.best_score_run:
            self.best_score_run = stats.max_score_run
            self.time_of_last_highscore = time.monotonic()
            self.highscore_episode = stats.episode_current
        kpi_bar.query_one("#kpi-ep-counter").update(f"Ep: {stats.episode_current} / {stats.episode_total}")
        kpi_bar.query_one("#kpi-avg-score").update(f"Avg Score (100): {stats.avg_score_100:.2f}")
        kpi_bar.query_one("#kpi-score-delta").update(f"Score Δ: {stats.score_delta:+.2f}")
        kpi_bar.query_one("#kpi-best-score").update(f"Best (Run): {self.best_score_run:.0f}")
        if self.time_of_last_highscore > 0:
            secs = int(time.monotonic() - self.time_of_last_highscore)
            time_str = f"{secs // 60}m {secs % 60}s ago" if secs > 60 else f"{secs}s ago"
            kpi_bar.query_one("#kpi-time-since-best").update(f"Time Since Best: {time_str} (Ep {self.highscore_episode})")

    def refresh_agent_lists(self):
        for i in range(2):
            self.query_one(f"#player_setup_{i}", PlayerSetupWidget).disabled = True
        self.run_worker(self.app.workspace_service.scan_for_trained_agents, name="scan_agents_worker", thread=True)

    @on(Worker.StateChanged)
    def on_worker_state_changed(self, event: Worker.StateChanged):
        if event.worker.name == "scan_agents_worker" and event.state == WorkerState.SUCCESS:
            for i in range(2):
                p_setup = self.query_one(f"#player_setup_{i}", PlayerSetupWidget)
                p_setup.populate_agent_list(event.worker.result)
                p_setup.disabled = False
            self._load_setup_settings()

    def _update_internal_players(self):
        for i in range(2):
            self.players[i] = self.query_one(f"#player_setup_{i}", PlayerSetupWidget).get_config()

    def _start_match(self):
        try:
            self._update_internal_players()
            self.app.workspace_service.ui_settings.update(self.get_setup_settings())

            setup = self.query_one(MatchSetup)
            num_games = int(setup.query_one("#num_games_input").value)
            w_str, h_str = str(setup.query_one("#arena_grid_size_select").value).split('x')

            for i, p_config in enumerate(self.players):
                if p_config.get("type") == "ai" and not p_config.get("agent_path"):
                    self.app.notify(f"Player {i+1} is set to AI but no checkpoint is selected.", severity="error")
                    return

            final_players =[p for p in self.players if p.get("type") != "none"]
            if not final_players:
                raise ValueError("Cannot start a match with no players.")

            self.query_one(MatchDashboard).clear()
            live_settings = self.app.workspace_service.get_live_ui_settings()

            match_params = {
                "game_name": self.app.game_name,
                "num_games": num_games,
                "players": final_players,
                "grid_size": (int(w_str), int(h_str)),
                "renderer_type": "ascii" if live_settings.get("arena_renderer_backend") == "ascii" else "image",
                "style_name": live_settings.get("snake_style", "classic"),
                "pulse_effect": live_settings.get("pulse_effect", "none"),
                "particle_effect": live_settings.get("particle_effect", "none"),
                "resolution": setup.query_one("#arena_res_select").value,
                "fps": float(setup.query_one("#arena_fps_select").value),
                "resolution": setup.query_one("#arena_res_select").value,
                "lookahead_depth": int(setup.query_one("#arena_depth_input").value or 3),
                "eval_epsilon": float(setup.query_one("#arena_eps_input").value or 0.0),
                "match_seed": setup.query_one("#arena_seed_input").value,
                "start_delay": int(setup.query_one("#arena_delay_input").value or 0),
                "human_start_dir": setup.query_one("#arena_human_dir_select").value,
                "human_input_queue": self.human_input_queue,
            }
            self.last_match_config = match_params
            self.post_message(self.StartMatch(**match_params))
            self.is_match_running = True
            self.view_mode = "live"
        except Exception as e:
            self.app.notify(f"Error starting match: {e}", severity="error")

    async def _switch_renderer(self, target_mode: bool):
        # Abort if the mode changed while we were waiting to execute
        if self.is_playback_mode != target_mode:
            return

        live_settings = self.app.workspace_service.get_live_ui_settings()
        backend = live_settings.get("arena_renderer_backend", "image")
        container = self.query_one("#game-renderer-container")
        renderers = container.query("ImageViewWidget, VideoPlaybackWidget, AsciiGameRendererWidget")

        if renderers:
            await renderers.first().remove()

        if target_mode:  # is_playback_mode == True
            from apps.tui.widgets.image_view_widget import VideoPlaybackWidget
            await container.mount(VideoPlaybackWidget(id="game-renderer", classes="arena-renderer-widget"))

            if self.latest_video_path:
                self.start_video_playback(self.latest_video_path)
                self.query_one(MatchDashboard).add_log_line(f"[dim]Playback started: {os.path.basename(self.latest_video_path)}[/dim]")

        elif backend != "ascii":
            from apps.tui.widgets.image_view_widget import ImageViewWidget
            await container.mount(ImageViewWidget(id="game-renderer", classes="arena-renderer-widget"))
        else:
            from .arena.ascii_renderer import AsciiGameRendererWidget
            await container.mount(AsciiGameRendererWidget(id="game-renderer", classes="arena-renderer-widget"))
            container.query_one(AsciiGameRendererWidget).update("[dim]Game view will appear here.[/dim]")

    def action_copy_match_log(self) -> None:
        log_widget = self.query_one(MatchDashboard).query_one(RichLog)
        log_text = "\n".join("".join(segment.text for segment in strip._segments) for strip in log_widget.lines)
        if log_text:
            self.app.copy_to_clipboard(log_text)
            self.app.notify("Match log copied.")
