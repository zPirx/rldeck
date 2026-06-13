"""
apps/tui/tabs/workspace_tab.py

FIXES:
- Resume crash: NoMatches ConfigurationTab — use _loaded_tabs guard before querying
  lazy-loaded tabs. ConfigurationTab only exists after the user visits it.
- Added safe_refresh_config() helper that checks _loaded_tabs before querying.
"""

import sys
import yaml
import tempfile
from typing import Optional

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import TabbedContent, TabPane
from textual import on

from .run_browser_tab import RunBrowserTab
from .fine_tune_lab_tab import FineTuneLabTab
from .analyze_tab import AnalyzeTab
from ..ui.messages import WorkspaceAction, RunsDataChanged, LaunchTraining, SetupFinetuneUI, LogWorkspace


class WorkspaceTab(Vertical):
    def compose(self) -> ComposeResult:
        with TabbedContent(id="workspace_sub_tabs"):
            with TabPane("Run Browser", id="run_browser_pane"):
                yield RunBrowserTab()
            with TabPane("Fine-Tune Lab", id="finetune_pane", disabled=True):
                yield FineTuneLabTab()
            with TabPane("Analysis Hub", id="analyze_pane", disabled=True):
                yield AnalyzeTab()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _safe_refresh_config(self, is_full_refresh: bool = True):
        """
        Refreshes all config-displaying widgets that are currently loaded.
        Guards against querying tabs that haven't been lazy-loaded yet,
        which caused the NoMatches: ConfigurationTab crash on resume.
        """
        from textual.css.query import NoMatches

        # Always safe — RunSetupTab is eagerly loaded
        try:
            self.app.query_one("RunSetupTab").refresh_ui_from_view_model()
        except NoMatches:
            pass

        # LiveConfigTreePreview is in the sidebar — always present
        try:
            self.app.query_one("LiveConfigTreePreview").refresh_from_view_model()
        except NoMatches:
            pass

        # ConfigurationTab is lazy-loaded — only refresh if it exists in the DOM
        if self.app._loaded_tabs.get("config_tab"):
            try:
                self.app.query_one("ConfigurationTab").refresh_from_view_model(
                    is_full_refresh=is_full_refresh
                )
            except NoMatches:
                pass

    # ------------------------------------------------------------------
    # Message handlers
    # ------------------------------------------------------------------

    @on(LogWorkspace)
    def on_log_workspace(self, event: LogWorkspace) -> None:
        """Handles log messages from the workspace service."""
        self.app.notify(event.line, title="Workspace")

    @on(SetupFinetuneUI)
    def on_setup_finetune_ui(self, message: SetupFinetuneUI) -> None:
        self.activate_finetune_tab(message.base_run_id)
        self.app.notify(f"Loaded config from run '{message.base_run_id}' into Fine-Tune Lab.")

        # FIXED: Use safe helper instead of direct query_one calls.
        # Previously crashed with NoMatches when ConfigurationTab hadn't been visited yet.
        self._safe_refresh_config(is_full_refresh=True)

        def deferred_focus():
            try:
                self.query_one(FineTuneLabTab).query_one("#finetune_new_run_name_input").focus()
            except Exception:
                pass

        self.call_later(deferred_focus)

    def activate_finetune_tab(self, base_run_id: str):
        finetune_tab = self.query_one(FineTuneLabTab)
        finetune_pane = self.query_one("#finetune_pane")
        finetune_pane.disabled = False
        self.query_one("#workspace_sub_tabs").active = "finetune_pane"
        finetune_tab.activate(base_run_id)

    @on(FineTuneLabTab.Launch)
    def on_fine_tune_lab_launch(self, event: FineTuneLabTab.Launch):
        if self.app.view_model.run_config is None:
            self.app.notify("Config invalid, cannot launch.", severity="error")
            return

        final_config = self.app.get_run_config_with_ui_overrides()
        final_config['metadata']['user_description'] = (
            f"Continuation of {self.app.view_model.base_preset_name}"
        )
        final_config['metadata']['run_name_prefix'] = event.new_run_name
        final_config['metadata']['continuation_mode'] = event.mode

        try:
            with tempfile.NamedTemporaryFile(
                mode='w', suffix='.yaml', delete=False, encoding='utf-8'
            ) as tmp:
                yaml.dump(final_config, tmp, sort_keys=False)
                temp_config_path = tmp.name
        except Exception as e:
            self.app.notify(f"Could not create temp config: {e}", severity="error")
            return

        command = [sys.executable, "-m", "apps.cli.main", "train", "--config", temp_config_path]

        output_dir_override = None
        if event.mode == "resume" and self.app.workspace_service.get_live_ui_settings().get(
            "overwrite_on_resume"
        ):
            run_details = self.app.view_model.metadata_manager.get_run_details(
                self.app.view_model.base_run_id_for_continuation
            )
            if run_details and run_details.get("output_path"):
                output_dir_override = run_details["output_path"]
                self.app.notify(
                    f"Resuming run in original folder: {output_dir_override}",
                    title="Overwrite Mode",
                )

        is_marl = self.app.view_model.run_config.agent.type == "multi"
        ipc_port = final_config.get("training", {}).get("ipc_port")

        self.post_message(
            LaunchTraining(
                command=command,
                temp_config_path=temp_config_path,
                is_marl=is_marl,
                ipc_port=ipc_port,
                run_output_dir=self.app.view_model.run_config.internal_resolved_output_dir,
                checkpoint_to_load_path=self.app.view_model.checkpoint_path_for_continuation,
                output_dir_override=output_dir_override,
            )
        )

        self.query_one("#workspace_sub_tabs").active = "run_browser_pane"
        self.query_one("#finetune_pane").disabled = True

    @on(FineTuneLabTab.Cancelled)
    def on_fine_tune_lab_cancel(self, event: FineTuneLabTab.Cancelled):
        self.query_one("#workspace_sub_tabs").active = "run_browser_pane"
        self.query_one("#finetune_pane").disabled = True
        self.app.view_model.clear_continuation_state()
