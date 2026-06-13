# apps/tui/app.py

import os
import sys
import json
import socket
import asyncio
import pathlib
import shutil
import logging
import uuid
import yaml
import tempfile
import time
from datetime import datetime
from collections import deque
from typing import List, Optional, Dict, Any

from pydantic import ValidationError
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Header, Footer, TabbedContent, TabPane, Static, Button, RichLog, Input, LoadingIndicator
from textual.binding import Binding
from textual.message import Message
from textual.worker import get_current_worker, Worker, WorkerState
from textual.css.query import NoMatches
from textual import on
from textual.reactive import reactive

from src.core.component_registry import ENV_REGISTRY, FEATURE_EXTRACTOR_REGISTRY, ALGORITHM_REGISTRY
from src.services.llm.llm_connector import LLMConnector
from src.services.llm.adapters.llama_cpp_adapter import LlamaCppAdapter
from src.models.model_factory import ModelFactory
from src.training.session_builder import TrainingSessionBuilder
from .ui.messages import (
    ProcessExited, MetricUpdate, ConfigChanged, LogWorkspace, WorkspaceAction,
    ArenaLog, ArenaResult, ArenaFrameUpdate, StatusUpdate, HighScoreAchieved,
    LaunchTraining, PresetsModified, AddToQuickParams, RemoveFromQuickParams,
    SwitchTab, RunsDataChanged, SetupFinetuneUI, WorkspaceActionCompleted,
    LiveVideoAvailable, RunNameUpdate, RunStarted, LogMessage
)
from .ui.view_models import ConfigViewModel
from .tabs.game_selection_tab import GameSelectionTab
from .tabs.run_browser_tab import RunBrowserTab
from .tabs.fine_tune_lab_tab import FineTuneLabTab
from .tabs.analyze_tab import AnalyzeTab
from .tabs.run_setup_tab import RunSetupTab
from .tabs.configuration_tab import ConfigurationTab
from .tabs.live_session_tab import LiveSessionTab, RequestContinueRun
from .tabs.logs_tab import LogsTab
from .tabs.rules_tab import RulesTab
from .tabs.settings_tab import SettingsTab
from .tabs.arena_tab import ArenaTab
from .tabs.server_tab import ServerTab
from .tabs.llm_autopilot_tab import LLMAutopilotTab
from .tabs.workspace_tab import WorkspaceTab
from .widgets.live_config_tree import LiveConfigTreePreview
from .widgets.action_controls import ActionControls
from .services.autopilot_service import AutopilotService
from .services.training_process_manager import TrainingProcessManager
from .services.workspace_service import WorkspaceService
from .services.model_manager import ModelManager
from .services.model_server_manager import ModelServerManager, ServerLog, ServerStatus
from .services.arena_service import ArenaService

APP_DIR = pathlib.Path(__file__).parent
DEFAULT_TRAINER_IPC_PORT = 61115
TAB_REFRESH_COOLDOWN = 5.0

class TrainingApp(App[None]):
    CSS_PATH =[
        (APP_DIR / "theme" / "_base.tcss").resolve(),
        (APP_DIR / "theme" / "_dialogs.tcss").resolve(),
        (APP_DIR / "theme" / "_run_setup.tcss").resolve(),
        (APP_DIR / "theme" / "_configuration.tcss").resolve(),
        (APP_DIR / "theme" / "_live_session.tcss").resolve(),
        (APP_DIR / "theme" / "_llm_server_logs.tcss").resolve(),
        (APP_DIR / "theme" / "_arena.tcss").resolve(),
        (APP_DIR / "theme" / "_settings.tcss").resolve(),
        (APP_DIR / "theme" / "_workspace.tcss").resolve(),
        (APP_DIR / "theme" / "_run_browser.tcss").resolve(),
        (APP_DIR / "theme" / "_fine_tune_lab.tcss").resolve(),
    ]

    BINDINGS =[
        Binding("ctrl+q", "quit", "Quit"),
        Binding("ctrl+b", "toggle_sidebar", "Toggle Sidebar"),
        Binding("ctrl+r", "refresh_presets", "Refresh Presets", show=True),
    ]

    current_run_output_dir: reactive[Optional[str]] = reactive(None)
    last_completed_run_id: reactive[Optional[str]] = reactive(None)
    workspace_busy = reactive(False)
    _active_run_name: Optional[str] = None

    def __init__(self, game_to_load: Optional[str] = None):
        super().__init__()
        self.game_to_load = game_to_load
        self.model_factory = ModelFactory()
        self.env_registry = ENV_REGISTRY
        self.feature_extractor_registry = FEATURE_EXTRACTOR_REGISTRY
        self.algorithm_registry = ALGORITHM_REGISTRY
        self.view_model = ConfigViewModel(model_factory=self.model_factory, app_bus=self)
        self.game_name: Optional[str] = None
        self.is_marl_run: bool = False
        self.is_initializing = True
        self._sidebar_should_be_hidden = False
        self.ui_update_complete_event = asyncio.Event()
        self.workspace_service = WorkspaceService(self)
        self.process_manager = TrainingProcessManager(self)
        self.model_manager = ModelManager()
        self.server_manager = ModelServerManager(self)
        self.arena_service = ArenaService(self)
        self.llm_connector: Optional[LLMConnector] = None
        self.autopilot_service: Optional[AutopilotService] = None
        self.workspace_service.load_ui_settings()

        self._pre_load_training_log: deque = deque(maxlen=1000)
        self._pre_load_event_log: deque = deque(maxlen=1000)

        self._tab_last_refresh_time: Dict[str, float] = {}
        self._loaded_tabs: Dict[str, bool] = {
            "run_setup_tab": True,
            "config_tab": False,
            "workspace_tab": False,
            "live_session_tab": False,
            "arena_tab": False,
            "llm_tab": False,
            "server_tab": False,
            "logs_main_tab": False,
            "rules_tab": False,
            "settings_tab": False
        }

    @property
    def ui_settings(self) -> Dict[str, Any]:
        return self.workspace_service.ui_settings

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="main_app_container"):
            with Vertical(id="main_content_area"):
                with TabbedContent(id="main_tabs", initial="game_selection_tab"):
                    with TabPane("Game Selection", id="game_selection_tab"):
                        yield GameSelectionTab()
            with Vertical(id="right_sidebar"):
                yield Static("Live Configuration", classes="sub-title")
                yield LiveConfigTreePreview(view_model=self.view_model, id="live_config_previewer")
        yield Footer()

    async def on_mount(self) -> None:
        self.title = "Grid World V1"
        self.sub_title = "The Intelligent Learning Framework"
        self.dark = True
        self._sidebar_should_be_hidden = self.ui_settings.get("sidebar_hidden", False)

        game_to_auto_load = self.game_to_load or self.ui_settings.get('last_game_name')
        if game_to_auto_load:
            await asyncio.sleep(0.1)
            await self.start_game_ui(game_to_auto_load)
            if self._sidebar_should_be_hidden:
                self.call_after_refresh(self.action_toggle_sidebar)
        else:
            self.is_initializing = False

    def notify(self, message: str, title: str = "", severity: str = "information", timeout: float = 3.0, **kwargs):
        """Overrides notify to ensure every popup is archived in the Event Log."""
        log_prefix = {"information": "INFO", "warning": "WARN", "error": "ERROR"}.get(severity, "EVENT")
        full_title = title if title else "System Notification"
        self.post_message(LogMessage(f"[{log_prefix}] {full_title}: {message}"))
        super().notify(message, title=title, severity=severity, timeout=timeout, **kwargs)

    @on(GameSelectionTab.GameSelected)
    async def on_game_selected(self, message: GameSelectionTab.GameSelected) -> None:
        await self.start_game_ui(message.game_name)

    async def start_game_ui(self, game_name: str):
        self.is_initializing = True
        self.game_name = game_name
        self._pre_load_training_log.clear()
        self._pre_load_event_log.clear()

        tabs = self.query_one(TabbedContent)

        for pane_id in["run_setup_tab", "config_tab", "rules_tab", "live_session_tab", "arena_tab", "llm_tab", "server_tab", "logs_main_tab", "workspace_tab", "settings_tab", "game_selection_tab"]:
            try: await tabs.remove_pane(pane_id)
            except NoMatches: pass

        await tabs.add_pane(TabPane("Run Setup", RunSetupTab(view_model=self.view_model), id="run_setup_tab"))
        await tabs.add_pane(TabPane("Configuration", Vertical(LoadingIndicator(), id="config_tab_loader"), id="config_tab"))
        await tabs.add_pane(TabPane("Workspace", Vertical(LoadingIndicator(), id="workspace_tab_loader"), id="workspace_tab"))
        await tabs.add_pane(TabPane("Live Session", Vertical(LoadingIndicator(), id="live_session_tab_loader"), id="live_session_tab"))
        await tabs.add_pane(TabPane("Arena", Vertical(LoadingIndicator(), id="arena_tab_loader"), id="arena_tab"))
        await tabs.add_pane(TabPane("Autopilot", Vertical(LoadingIndicator(), id="llm_tab_loader"), id="llm_tab"))
        await tabs.add_pane(TabPane("Server", Vertical(LoadingIndicator(), id="server_tab_loader"), id="server_tab"))
        await tabs.add_pane(TabPane("Logs", Vertical(LoadingIndicator(), id="logs_main_tab_loader"), id="logs_main_tab"))
        await tabs.add_pane(TabPane("Rules", Vertical(LoadingIndicator(), id="rules_tab_loader"), id="rules_tab"))
        await tabs.add_pane(TabPane("Settings", Vertical(LoadingIndicator(), id="settings_tab_loader"), id="settings_tab"))

        adapter = LlamaCppAdapter(server_url=self.ui_settings.get("llm_endpoint", "http://127.0.0.1:8080"))
        self.llm_connector = LLMConnector(adapter=adapter)
        self.autopilot_service = AutopilotService(self, self.view_model, self.llm_connector, "./workspace/sandbox")

        self.query_one(RunSetupTab).trigger_deep_rescan()
        self._tab_last_refresh_time["run_setup_tab"] = time.time()

    async def _load_tab_content(self, tab_id: str):
        if self._loaded_tabs.get(tab_id, False): return

        tabs = self.query_one(TabbedContent)
        try:
            pane = tabs.get_pane(tab_id)
            await pane.query(Vertical).remove()

            if tab_id == "config_tab": await pane.mount(ConfigurationTab(view_model=self.view_model))
            elif tab_id == "workspace_tab": await pane.mount(WorkspaceTab())
            elif tab_id == "live_session_tab": await pane.mount(LiveSessionTab())
            elif tab_id == "arena_tab": await pane.mount(ArenaTab())
            elif tab_id == "llm_tab": await pane.mount(LLMAutopilotTab(view_model=self.view_model))
            elif tab_id == "server_tab": await pane.mount(ServerTab())
            elif tab_id == "logs_main_tab":
                widget = LogsTab()
                await pane.mount(widget)
                self.call_after_refresh(lambda: self._pour_logs_into_widget(widget))
            elif tab_id == "rules_tab": await pane.mount(RulesTab(view_model=self.view_model))
            elif tab_id == "settings_tab":
                tab_ids_for_settings =["run_setup_tab", "arena_tab", "llm_tab", "config_tab", "server_tab", "workspace_tab"]
                await pane.mount(SettingsTab(view_model=self.view_model, settings=self.ui_settings, tab_ids=tab_ids_for_settings))

            self._loaded_tabs[tab_id] = True
            await asyncio.sleep(0.05)
        except NoMatches:
            pass

    def _pour_logs_into_widget(self, logs_tab_widget):
        if self._pre_load_event_log:
            try:
                for line in self._pre_load_event_log: logs_tab_widget.add_event_log_line(line)
            except Exception: pass
        if self._pre_load_training_log:
            try:
                from .tabs.training_log_tab import TrainingLogTab
                training_log = logs_tab_widget.query_one(TrainingLogTab)
                for line in self._pre_load_training_log: training_log.add_log_line(line)
            except Exception: pass

        self._pre_load_training_log.clear()
        self._pre_load_event_log.clear()

    @on(TabbedContent.TabActivated)
    async def on_tab_activated(self, event: TabbedContent.TabActivated) -> None:
        if self.is_initializing: return

        tab_id = event.pane.id

        if not self._loaded_tabs.get(tab_id, False):
            await self._load_tab_content(tab_id)

        now = time.time()
        last_refresh = self._tab_last_refresh_time.get(tab_id, 0)
        should_refresh = (now - last_refresh) > TAB_REFRESH_COOLDOWN

        if tab_id == "llm_tab":
            try: self.query_one(LLMAutopilotTab).query_one("#llm_chat_input").focus()
            except NoMatches: pass
        elif tab_id == "arena_tab":
            if should_refresh:
                try: self.query_one(ArenaTab).refresh_agent_lists()
                except NoMatches: pass
                self._tab_last_refresh_time[tab_id] = now
        elif tab_id == "workspace_tab":
            if should_refresh:
                try: self.query_one(WorkspaceTab).query_one(RunBrowserTab).refresh_runs_table()
                except NoMatches: pass
                self._tab_last_refresh_time[tab_id] = now
        elif tab_id == "settings_tab":
             if should_refresh:
                 try: self.query_one(SettingsTab).on_config_changed()
                 except NoMatches: pass
                 self._tab_last_refresh_time[tab_id] = now

    def action_refresh_presets(self) -> None:
        try:
            self.query_one(RunSetupTab).trigger_deep_rescan()
            self.notify("✅ Refreshing presets from disk...")
            self._tab_last_refresh_time["run_setup_tab"] = time.time()
        except NoMatches:
            self.notify("Cannot refresh: Run Setup tab not found.", severity="warning")

    def action_toggle_sidebar(self) -> None:
        try:
            self.query_one("#right_sidebar").toggle_class("-hidden")
        except NoMatches:
            pass

    def action_launch_external_plotter(self) -> None:
        import subprocess
        plotter_path = os.path.join(os.getcwd(), "tools", "live_plotter_qt.py")
        if not os.path.exists(plotter_path):
            self.notify(f"Plotter not found at {plotter_path}", severity="error")
            return
        try:
            subprocess.Popen([sys.executable, plotter_path],
                             cwd=os.getcwd(),
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            self.notify("Launching external Qt plotter...", title="Tools")
        except Exception as e:
            self.notify(f"Failed to launch plotter: {e}", severity="error")

    def action_quit(self) -> None:
        try:
            arena_tab = self.query_one(ArenaTab)
            if arena_tab.is_playback_mode: arena_tab.stop_video_playback()
        except NoMatches: pass
        self.workers.cancel_all()
        if self.is_mounted:
            self.workspace_service.ui_settings.update(self.workspace_service.get_live_ui_settings())
        self.workspace_service.save_ui_settings()
        if self.server_manager.is_running():
            self.server_manager.stop_server()
        self.exit()

    @on(Worker.StateChanged)
    def on_worker_state_changed(self, event: Worker.StateChanged) -> None:
        if event.worker.name == "rescan_presets_worker" and event.state == WorkerState.SUCCESS:
            try:
                run_setup_tab = self.query_one(RunSetupTab)
                run_setup_tab.refresh_ui_from_view_model()
                if self.is_initializing:
                    last_preset = self.ui_settings.get("last_selected_preset")
                    if last_preset: self.view_model.load_preset(last_preset)

                    all_tab_panes = [tp.id for tp in self.query(TabPane) if tp.id is not None]
                    desired_startup_tab = self.ui_settings.get("startup_tab_id", "run_setup_tab")
                    if desired_startup_tab in all_tab_panes:
                         self.query_one(TabbedContent).active = desired_startup_tab
                    self.is_initializing = False
            except NoMatches:
                pass

    @on(ConfigChanged)
    async def on_config_changed(self, message: ConfigChanged) -> None:
        if self.is_initializing and message.source not in["system_load", "system", "test"]: return
        try:
            for tree in self.query(LiveConfigTreePreview): tree.refresh_from_view_model()
            if self._loaded_tabs.get("config_tab"):
                for tab in self.query(ConfigurationTab): tab.refresh_from_view_model(is_full_refresh=message.is_full_refresh)
            for tab in self.query(RunSetupTab): tab.refresh_ui_from_view_model()
            if self._loaded_tabs.get("settings_tab"):
                for tab in self.query(SettingsTab): tab.on_config_changed()
        finally:
            self.ui_update_complete_event.set()

    @on(SwitchTab)
    def on_switch_tab(self, message: SwitchTab) -> None:
        try: self.query_one(TabbedContent).active = message.tab_id
        except NoMatches: self.notify(f"Could not switch to tab '{message.tab_id}'; not found.", severity="error")

    @on(LogMessage)
    def on_log_message(self, message: LogMessage) -> None:
        line = message.log_line
        timestamp = datetime.now().strftime("%H:%M:%S")
        formatted_event = f"[{timestamp}] {line}"
        try:
            if self.arena_service.match_in_progress:
                if self._loaded_tabs.get("arena_tab"):
                    self.query_one(ArenaTab).update_log(line)
            else:
                if self._loaded_tabs.get("logs_main_tab"):
                    self.query_one(LogsTab).add_event_log_line(f"[dim]{formatted_event}[/dim]")
                else:
                    self._pre_load_event_log.append(f"[dim]{formatted_event}[/dim]")
        except NoMatches: pass

    @on(LaunchTraining)
    def on_launch_training(self, message: LaunchTraining) -> None:
        if self.view_model.run_config is None:
            self.notify("Cannot launch training: Configuration is invalid.", severity="error")
            return

        builder = TrainingSessionBuilder(
            run_config=self.view_model.run_config,
            model_factory=self.model_factory,
            env_registry=self.env_registry,
            feature_extractor_registry=self.feature_extractor_registry,
            algorithm_registry=self.algorithm_registry
        )

        if self._loaded_tabs.get("logs_main_tab"):
            try:
                from .tabs.training_log_tab import TrainingLogTab
                self.query_one(LogsTab).query_one(TrainingLogTab).clear_log()
            except NoMatches: pass

        self.is_marl_run = message.is_marl
        self.current_run_output_dir = builder.resolved_output_dir
        final_command = list(message.command)
        live_settings = self.workspace_service.get_live_ui_settings()
        if message.checkpoint_to_load_path: final_command.extend(["--resume_from_checkpoint", message.checkpoint_to_load_path])
        if message.output_dir_override: final_command.extend(["--output_dir", message.output_dir_override])

        self.process_manager.start_training(final_command, message.temp_config_path)
        self.notify(f"Launching {self.game_name} ({self.view_model.run_config.agent.algorithm})", title="Training Started")

        async def _prepare_live_view():
            if self.ui_settings.get("auto_switch_to_live_session", True):
                self.query_one(TabbedContent).active = "live_session_tab"
            timeout, start = 10.0, time.time()
            while not self._loaded_tabs.get("live_session_tab") and (time.time() - start < timeout):
                await asyncio.sleep(0.05)

            if self._loaded_tabs.get("live_session_tab"):
                try:
                    live_tab = self.query_one(LiveSessionTab)
                    live_tab.set_active(True, is_marl=self.is_marl_run)
                    live_tab.set_run_name(builder.run_folder_name)
                except NoMatches: pass

        self.run_worker(_prepare_live_view())

    @on(RunNameUpdate)
    def on_run_name_update(self, message: RunNameUpdate) -> None:
        self._active_run_name = message.run_name
        if self._loaded_tabs.get("live_session_tab"):
            try: self.query_one(LiveSessionTab).set_run_name(message.run_name)
            except: pass
        preset_name = self.view_model.base_preset_name or "ad_hoc"
        self.post_message(RunStarted(run_id=message.run_name, preset_name=preset_name, start_time=datetime.now().timestamp()))

    @on(RequestContinueRun)
    def on_request_continue_run(self, message: RequestContinueRun) -> None:
        run_id = self.last_completed_run_id
        if not run_id: self.notify("No completed run is available to continue.", severity="error"); return
        run_details = self.view_model.metadata_manager.get_run_details(run_id)
        if not run_details or not run_details.get("output_path"): self.notify(f"Could not find output path for run '{run_id}'.", severity="error"); return
        run_path = run_details["output_path"]
        chkpt_base = os.path.join(run_path, "checkpoints")
        if not os.path.isdir(chkpt_base): self.notify(f"No checkpoints found for run '{run_id}'.", severity="error"); return
        try:
            all_chkpts =[os.path.join(chkpt_base, d) for d in os.listdir(chkpt_base) if os.path.isdir(os.path.join(chkpt_base, d))]
            if not all_chkpts: self.notify(f"No checkpoint directories found in {chkpt_base}", severity="error"); return
            checkpoint_path = max(all_chkpts, key=os.path.getmtime)
        except Exception as e: self.notify(f"Error finding latest checkpoint: {e}", severity="error"); return
        success, error_msg = self.view_model.prepare_run_for_continuation(checkpoint_path, run_id)
        if not success: self.notify(f"Failed to prepare run for continuation: {error_msg}", severity="error"); return
        self.view_model.update_parameter("training.num_episodes", message.new_total_episodes)
        final_config = self.get_run_config_with_ui_overrides()
        final_config['metadata']['user_description'] = f"Continuation of {self.view_model.base_preset_name}"
        final_config['metadata']['run_name_prefix'] = f"resume_{run_id}"
        final_config['metadata']['continuation_mode'] = "resume"
        try:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as tmp:
                yaml.dump(final_config, tmp, sort_keys=False)
                temp_config_path = tmp.name
        except Exception as e: self.notify(f"Could not create temp config: {e}", severity="error"); return
        command =[sys.executable, "-m", "apps.cli.main", "train", "--config", temp_config_path]
        is_marl = self.view_model.run_config.agent.type == "multi"
        ipc_port = final_config.get("training", {}).get("ipc_port")
        self.post_message(LaunchTraining(command=command, temp_config_path=temp_config_path, is_marl=is_marl, ipc_port=ipc_port, run_output_dir=self.view_model.run_config.internal_resolved_output_dir, checkpoint_to_load_path=self.view_model.checkpoint_path_for_continuation, output_dir_override=None))

    @on(AddToQuickParams)
    def on_add_to_quick_params(self, message: AddToQuickParams):
        self.workspace_service.add_quick_param_path(message.path)
        self.notify(f"Added '{message.path}' to Quick Parameters.")
        try: self.query_one(RunSetupTab).refresh_config_trees()
        except NoMatches: pass

    def get_run_config_with_ui_overrides(self) -> Dict[str, Any]:
        final_config = self.view_model.live_config_dict.copy()
        if self.view_model.base_preset_name: final_config["_base_preset_name_for_logging"] = self.view_model.base_preset_name
        settings = self.workspace_service.get_live_ui_settings()
        final_config.setdefault("training", {}).update({'summary_log_interval_episodes': settings.get('summary_log_interval_episodes', 100)})
        output_cfg = final_config.setdefault("output_settings_config", {})
        output_cfg.update({'save_final_outputs': settings.get('save_final_videos', True) or settings.get('save_final_checkpoint', True), 'save_interim_outputs': (settings.get('save_interim_videos', False) or settings.get('save_interim_summaries', False) or settings.get('save_interim_checkpoints', False))})
        output_cfg.setdefault("video_saving_params", {}).update({'output_resolution_str': settings.get('output_resolution_str', "Original"), 'live_view_resolution': settings.get('live_view_resolution', "320x320"), 'snapshot_interval_episodes': settings.get('video_interval', 500)})
        final_config.setdefault("checkpoint_manager_config", {}).update({'save_final_checkpoint': settings.get('save_final_checkpoint', True), 'save_interim_checkpoints': settings.get('save_interim_checkpoints', False), 'checkpoint_interval_episodes': settings.get('checkpoint_interval_episodes', 500)})
        final_config.setdefault("game_setup", {}).setdefault("renderer_config", {}).update({'style_name': settings.get("snake_style", "classic"), 'pulse_effect_name': settings.get("pulse_effect", "none"), 'particle_effect_name': settings.get("particle_effect", "none")})
        return final_config

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.screen.focus()

    @on(ProcessExited)
    def on_process_exited(self, message: ProcessExited) -> None:
        if self._loaded_tabs.get("live_session_tab"):
            try: self.query_one(LiveSessionTab).on_process_exited(message)
            except: pass
        if self._loaded_tabs.get("workspace_tab"):
            try: self.query_one(RunBrowserTab).on_process_exited(message)
            except: pass

        run_output_dir = message.run_output_dir
        live_settings = self.workspace_service.get_live_ui_settings()
        delete_enabled = live_settings.get("delete_on_interrupt", True)
        should_delete = (message.reason == "interrupted") and delete_enabled

        if message.reason == "interrupted":
             msg_title = "Run Interrupted"; msg_text = "Training process was stopped by user."
             if should_delete: msg_text += " Deleting output folder..."
        elif message.reason == "error":
             msg_title = "Run Failed"; msg_text = "Training process exited with an error."
        else:
             msg_title = "Run Complete"; msg_text = "Training process finished successfully."

        self.notify(msg_text, title=msg_title, severity="error" if message.reason=="error" else "information")

        if run_output_dir:
            if should_delete:
                try:
                    if os.path.exists(run_output_dir): shutil.rmtree(run_output_dir)
                    self.post_message(LogMessage(f"Deleted run folder: {run_output_dir}"))
                    if self._active_run_name: self.view_model.metadata_manager.delete_training_run(self._active_run_name)
                    else: self.workspace_service.execute_action(action_id="sync_runs")
                    self.last_completed_run_id = None
                    if self._loaded_tabs.get("workspace_tab"):
                        try: self.query_one(RunBrowserTab).on_process_exited(message)
                        except NoMatches: pass
                except Exception as e: self.notify(f"Failed to clean up run: {e}", severity="error")
            else:
                self.last_completed_run_id = os.path.basename(run_output_dir)
                self.workspace_service.execute_action(action_id="sync_runs")
                if self._loaded_tabs.get("workspace_tab"):
                    try: self.query_one(RunBrowserTab).on_process_exited(message)
                    except NoMatches: pass
        self.current_run_output_dir = None; self._active_run_name = None

    @on(RunsDataChanged)
    def on_runs_data_changed(self, event: RunsDataChanged) -> None:
        self.notify("Run database synced. Refreshing views...")
        self._tab_last_refresh_time.pop("workspace_tab", None)
        self._tab_last_refresh_time.pop("arena_tab", None)
        if self._loaded_tabs.get("workspace_tab"):
            try: self.query_one(RunBrowserTab).refresh_runs_table()
            except NoMatches: pass
        if self._loaded_tabs.get("arena_tab"):
            try: self.query_one(ArenaTab).refresh_agent_lists()
            except NoMatches: pass

    @on(MetricUpdate)
    def on_metric_update(self, message: MetricUpdate):
        if self._loaded_tabs.get("live_session_tab"):
            try: self.query_one(LiveSessionTab).on_metric_update(message)
            except: pass
        if self._loaded_tabs.get("arena_tab"):
            try: self.query_one(ArenaTab)._update_kpi_bar(message)
            except: pass
        if self._loaded_tabs.get("workspace_tab"):
            try: self.query_one(RunBrowserTab).on_metric_update(message)
            except: pass

    @on(RunStarted)
    def on_run_started(self, message: RunStarted) -> None:
        if self._loaded_tabs.get("workspace_tab"):
            try: self.query_one(RunBrowserTab).on_run_started(message)
            except: pass

    @on(StatusUpdate)
    def on_status_update(self, message: StatusUpdate):
        if self._loaded_tabs.get("live_session_tab"):
            try: self.query_one(LiveSessionTab).on_status_update(message)
            except: pass

    @on(ArenaTab.StartMatch)
    def on_arena_tab_start_match(self, message: ArenaTab.StartMatch) -> None:
        self.run_worker(self.arena_service.run_match(**message.match_params), exclusive=True, group="arena_match")

    @on(ArenaTab.StopMatch)
    def on_arena_tab_stop_match(self, message: ArenaTab.StopMatch) -> None:
        self.workers.cancel_group(self, "arena_match")
        self.notify("Stopping arena match...")

    @on(ArenaLog)
    def on_arena_log(self, message: ArenaLog) -> None:
        if self._loaded_tabs.get("arena_tab"):
             try: self.query_one(ArenaTab).update_log(message.line)
             except NoMatches: pass

    @on(ArenaResult)
    def on_arena_result(self, message: ArenaResult) -> None:
        if self._loaded_tabs.get("arena_tab"):
             try: self.query_one(ArenaTab).add_result(message.result)
             except NoMatches: pass

    @on(ArenaFrameUpdate)
    def on_arena_frame_update(self, message: ArenaFrameUpdate) -> None:
        if self._loaded_tabs.get("arena_tab"):
             try: self.query_one(ArenaTab).update_frame(message.game_state)
             except NoMatches: pass

    @on(LiveVideoAvailable)
    def on_live_video_available(self, message: LiveVideoAvailable) -> None:
        if self._loaded_tabs.get("arena_tab"):
             try: self.query_one(ArenaTab).handle_new_live_video(message.video_path)
             except NoMatches: pass

    @on(HighScoreAchieved)
    def on_high_score_achieved(self, message: HighScoreAchieved) -> None:
        if self.game_name: self.workspace_service.save_high_score(self.game_name, message.new_score)

    @on(ServerTab.StartServer)
    def on_server_tab_start_server(self, message: ServerTab.StartServer) -> None:
        self.server_manager.start_server(message.command_list, message.env_vars)

    @on(ServerTab.StopServer)
    def on_server_tab_stop_server(self, message: ServerTab.StopServer) -> None:
        self.server_manager.stop_server()

    @on(ServerTab.ModelSelected)
    def on_server_tab_model_selected(self, message: ServerTab.ModelSelected) -> None:
        self.ui_settings['last_selected_model'] = message.model_name
        if self.autopilot_service: self.autopilot_service.load_toolset_for_model(message.model_config)

    @on(ServerLog)
    def on_server_log(self, message: ServerLog) -> None:
        if self._loaded_tabs.get("server_tab"):
             try: self.query_one(ServerTab).add_log_line(message.line, message.is_stderr)
             except NoMatches: pass

    @on(ServerStatus)
    def on_server_status(self, message: ServerStatus) -> None:
        if self._loaded_tabs.get("server_tab"):
             try: self.query_one(ServerTab).update_server_status(message.is_running, message.status_text)
             except NoMatches: pass

    # Action Handlers from ActionControls (Live Session)
    def on_action_controls_launch_plotter(self, message: ActionControls.LaunchPlotter):
        self.action_launch_external_plotter()

    def on_action_controls_finish_run(self, message: ActionControls.FinishRun):
        self.process_manager.stop_training(reason="completed")

    def on_action_controls_interrupt_run(self, message: ActionControls.InterruptRun):
        self.process_manager.stop_training(reason="interrupted")

    def on_action_controls_save_summary_log(self, message: ActionControls.SaveSummaryLog):
        self.send_ipc_command({"command": "request_save_summary"})
        self.notify("Requested mid-training summary save.", title="Summary Saved")

    def send_ipc_command(self, command_dict: Dict[str, Any]):
        if not self.process_manager.is_running():
            self.notify("Cannot send command: No training process is active.", severity="warning"); return
        port = self.view_model.get_parameter("training.ipc_port") or DEFAULT_TRAINER_IPC_PORT
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(2.0); s.connect(('localhost', port)); s.sendall(json.dumps(command_dict).encode('utf-8'))
        except (socket.timeout, ConnectionRefusedError) as e:
            self.notify(f"IPC Error: Could not connect to trainer on port {port}.", severity="error")

    @on(WorkspaceActionCompleted)
    def on_workspace_action_completed(self, message: WorkspaceActionCompleted) -> None: self.workspace_busy = False

    @on(SettingsTab.SaveSettingsPressed)
    def on_save_settings_pressed(self, message: SettingsTab.SaveSettingsPressed) -> None:
        self.workspace_service.ui_settings.update(self.workspace_service.get_live_ui_settings()); self.workspace_service.save_ui_settings()
        self.notify("✅ Settings saved successfully.")

    
