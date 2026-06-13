import json
import uuid
import os
import sys
from datetime import datetime
from typing import Optional, List, Dict, Any, Set

from textual.widgets import Button, Static, DataTable, Input, Label
from textual.widgets._data_table import RowKey
from textual.containers import Vertical, Horizontal
from textual.message import Message
from textual.binding import Binding
from textual import on, events
from textual.worker import Worker, WorkerState
from rich.text import Text
from rich.table import Table

from ..ui.messages import WorkspaceAction, SetupFinetuneUI, RunStarted, MetricUpdate, ProcessExited
from ..widgets.modal_dialogs import InputDialog, ConfirmationDialog, DeleteRunDialog, CleanOrphansDialog

class RunBrowserTab(Vertical):
    # CRITICAL FIX: The action name must NOT start with 'action_' in the string mapping!
    BINDINGS =[Binding("space", "toggle_run_selection", "Toggle Selection")]

    class RunSelected(Message):
        def __init__(self, run_id: Optional[str], run_path: Optional[str]):
            super().__init__()
            self.run_id = run_id
            self.run_path = run_path

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.sort_by = "timestamp_end"
        self.sort_order = "DESC"
        self.selected_run_id: Optional[str] = None
        self.selected_run_path: Optional[str] = None
        self._active_run_id: Optional[str] = None
        self._active_run_metrics: Dict[str, Any] = {}

        self.checked_runs: Set[str] = set()

    def compose(self):
        with Horizontal(classes="button-bar"):
            yield Button("Re-Scan & Sync Runs", id="sync_runs_btn")
            yield Button("Clean Orphans", id="clean_orphans_btn", variant="warning", tooltip="Deletes folders in output/ with no DB entry")

        with Vertical(id="workspace_panels"):
            with Vertical(id="run_browser_group", classes="workspace-group"):
                with Horizontal(id="run_filter_bar"):
                    yield Input(placeholder="Search by ID or Preset...", id="run_search_input")
                    yield Label("Score >=", classes="label")
                    yield Input(placeholder="Min", id="min_score_filter_input", type="number", classes="score-input")
                    yield Label("Score <", classes="label")
                    yield Input(placeholder="Max", id="max_score_filter_input", type="number", classes="score-input")
                    yield Button("All", id="select_all_btn", classes="tiny-btn")
                    yield Button("None", id="deselect_all_btn", classes="tiny-btn")
                yield DataTable(id="runs_table", cursor_type="row")

            with Vertical(id="run_details_group", classes="workspace-group -hidden"):
                with Horizontal():
                    yield Button("Fine-Tune", id="finetune_run_btn", variant="success")
                    yield Button("Load Config", id="load_config_btn")
                    yield Button("Open Folder", id="open_folder_btn")
                    yield Button("Delete Run...", id="delete_run_btn", variant="error")
                yield Static(id="run_details_content", markup=True)

    def on_mount(self) -> None:
        self.query_one("#run_browser_group").border_title = "Training Run Browser (Spacebar or Click to select)"
        self.query_one("#run_details_group").border_title = "Details & Actions"
        table = self.query_one(DataTable)

        table.add_column("✓", key="sel", width=3)
        table.add_column(Text("Run ID"), key="run_id")
        table.add_column(Text("Preset"), key="preset_name")
        table.add_column(Text("Max Score"), key="max_score")
        table.add_column(Text("Finished At"), key="timestamp_end")

        if hasattr(self.app, "_active_run_name") and self.app._active_run_name:
            self._active_run_id = self.app._active_run_name
            proc_mgr = getattr(self.app, "process_manager", None)
            latest = proc_mgr.latest_metrics_snapshot if proc_mgr else None
            self._active_run_metrics = {
                "max_score": latest.get("max_score_run", 0.0) if latest else 0.0,
                "eta": latest.get("eta_str", "Calculating...") if latest else "Calculating..."
            }

        self.refresh_runs_table()
        self.watch(self.app, "workspace_busy", self._on_workspace_busy_changed)

    def _toggle_run(self, run_id: str, row_key: RowKey):
        """Internal helper to toggle a checkbox visually and in state."""
        if run_id == self._active_run_id or not run_id: return
        table = self.query_one(DataTable)
        if run_id in self.checked_runs:
            self.checked_runs.remove(run_id)
            table.update_cell(row_key, "sel", Text("[ ]", style="dim"))
        else:
            self.checked_runs.add(run_id)
            table.update_cell(row_key, "sel", Text("[✓]", style="bold green"))
        self._update_details_panel_buttons()

    def action_toggle_run_selection(self):
        """Keyboard Spacebar handler."""
        table = self.query_one(DataTable)
        try:
            row_key = table.coordinate_to_cell_key(table.cursor_coordinate).row_key
            self._toggle_run(row_key.value, row_key)
        except Exception: pass

    @on(DataTable.RowHighlighted)
    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted):
        """Updates the Details Panel smoothly as you arrow up/down the list."""
        run_id = event.row_key.value if event.row_key else None
        self._update_details_panel(run_id)

    @on(DataTable.RowSelected)
    def on_data_table_row_selected(self, event: DataTable.RowSelected):
        """Handles Mouse Clicks and Enter key."""
        table = self.query_one(DataTable)
        run_id = event.row_key.value if event.row_key else None

        # Determine if they clicked column 0 (Checkbox)
        is_checkbox_click = False
        if hasattr(table, 'hover_coordinate') and table.hover_coordinate is not None:
            if table.hover_coordinate.column == 0:
                is_checkbox_click = True

        if is_checkbox_click and run_id:
            self._toggle_run(run_id, event.row_key)

        # Ensure details panel is up to date (e.g. if they clicked a different row)
        self._update_details_panel(run_id)
        event.stop()

    def _handle_select_all(self):
        table = self.query_one(DataTable)
        for row_key in table.rows:
            run_id = row_key.value
            if run_id != self._active_run_id:
                self.checked_runs.add(run_id)
                table.update_cell(row_key, "sel", Text("[✓]", style="bold green"))
        self._update_details_panel_buttons()

    def _handle_deselect_all(self):
        table = self.query_one(DataTable)
        self.checked_runs.clear()
        for row_key in table.rows:
            table.update_cell(row_key, "sel", Text("[ ]", style="dim"))
        self._update_details_panel_buttons()

    def on_run_started(self, message: RunStarted):
        self._active_run_id = message.run_id
        self._active_run_metrics = {"max_score": 0.0, "eta": "Calculating..."}
        self.refresh_runs_table()

    def on_metric_update(self, message: MetricUpdate):
        if self._active_run_id:
            payload = message.payload
            self._active_run_metrics["max_score"] = payload.max_score_run
            self._active_run_metrics["eta"] = payload.eta_str
            try:
                table = self.query_one(DataTable)
                table.update_cell(self._active_run_id, "max_score", Text(f"{payload.max_score_run:.1f}", style="bold green"))
                table.update_cell(self._active_run_id, "timestamp_end", Text(f"ETA: {payload.eta_str}", style="bold green"))
            except Exception: pass

    def on_process_exited(self, message: ProcessExited):
        self._active_run_id = None
        self._active_run_metrics = {}
        self.refresh_runs_table()

    def refresh_runs_table(self):
        if hasattr(self.app, "_active_run_name") and self.app._active_run_name:
            self._active_run_id = self.app._active_run_name
        else: self._active_run_id = None

        table = self.query_one(DataTable)
        if not self._active_run_id: table.loading = True

        search_query = self.query_one("#run_search_input").value
        max_score_str = self.query_one("#max_score_filter_input").value
        min_score_str = self.query_one("#min_score_filter_input").value

        self.run_worker(
            lambda: self.app.view_model.metadata_manager.find_training_runs(
                run_id_query=search_query,
                max_score_less_than=float(max_score_str) if max_score_str else None,
                min_score=float(min_score_str) if min_score_str else None,
                sort_by=self.sort_by, sort_order=self.sort_order
            ),
            name="find_runs_worker", thread=True, exclusive=True
        )

    @on(Worker.StateChanged)
    def on_worker_state_changed(self, event: Worker.StateChanged) -> None:
        if event.worker.name == "find_runs_worker" and event.state == WorkerState.SUCCESS:
            self._render_table(event.worker.result)

    def _render_table(self, db_runs: List[Dict[str, Any]]):
        table = self.query_one(DataTable)
        table.loading = False

        if hasattr(self.app, "_active_run_name") and self.app._active_run_name:
            self._active_run_id = self.app._active_run_name
        else: self._active_run_id = None

        display_runs = list(db_runs)

        if self._active_run_id:
            active_run_in_db = next((r for r in display_runs if r['run_id'] == self._active_run_id), None)
            if active_run_in_db:
                active_run_in_db['is_active'] = True
                active_run_in_db['timestamp_end'] = float('inf')
            else:
                virtual_run = {
                    'run_id': self._active_run_id, 'preset_name': "Active Session",
                    'max_score': self._active_run_metrics.get("max_score", 0.0),
                    'timestamp_end': float('inf'), 'is_active': True
                }
                display_runs.append(virtual_run)

        display_runs.sort(key=lambda r: r.get(self.sort_by) if r.get(self.sort_by) is not None else 0, reverse=(self.sort_order == "DESC"))

        previous_selection = self.selected_run_id or self.app.ui_settings.get("last_selected_run_id")
        table.clear()

        for column in table.columns.values():
            if column.key == "sel": continue
            label_text = column.label.plain if isinstance(column.label, Text) else str(column.label)
            label_text = label_text.replace(" ↓", "").replace(" ↑", "")
            if column.key == self.sort_by:
                label_text += " ↓" if self.sort_order == "DESC" else " ↑"
            column.label = Text(label_text)

        row_to_highlight = 0

        for i, run in enumerate(display_runs):
            run_id = run.get("run_id", "N/A")
            is_active = run.get("is_active", False)

            checkbox_str = Text("[✓]", style="bold green") if run_id in self.checked_runs else Text("[ ]", style="dim")

            if is_active:
                base_style = "bold green"
                id_text = Text(f"🏃 {run_id}", style=base_style)
                preset_text = Text("Active Session", style=base_style)
                live_score = self._active_run_metrics.get("max_score", 0.0)
                live_eta = self._active_run_metrics.get("eta", "Running...")
                score_text = Text(f"{live_score:.1f}", style=base_style)
                time_text = Text(f"ETA: {live_eta}", style=base_style)
                checkbox_str = Text("")
            else:
                base_style = "on #4A3C0A" if run_id == self.app.last_completed_run_id else ""
                id_text = Text(run_id, style=base_style)
                preset_text = Text(run.get("preset_name", "N/A"), style=base_style)
                m_score = run.get("max_score")
                score_text = Text(f"{m_score:.1f}" if m_score is not None else "N/A", style=base_style)

                ts = run.get("timestamp_end", 0)
                time_str = datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M:%S') if ts and ts != float('inf') else "N/A"
                time_text = Text(time_str, style=base_style)

            table.add_row(checkbox_str, id_text, preset_text, score_text, time_text, key=run_id)

            if run_id == previous_selection:
                row_to_highlight = i

        if table.row_count > 0:
            table.move_cursor(row=row_to_highlight, animate=False)
            try:
                auto_selected_run_id = table.coordinate_to_cell_key(table.cursor_coordinate).row_key.value
                self._update_details_panel(auto_selected_run_id)
            except Exception: pass

    def _on_workspace_busy_changed(self, is_busy: bool) -> None:
        self.query_one("#sync_runs_btn").disabled = is_busy
        self.query_one("#clean_orphans_btn").disabled = is_busy
        self._update_details_panel_buttons()

    def _update_details_panel_buttons(self) -> None:
        is_run_selected = self.selected_run_id is not None
        is_busy = self.app.workspace_busy
        is_selection_active = (self.selected_run_id == self._active_run_id and self._active_run_id is not None)

        self.query_one("#load_config_btn").disabled = not is_run_selected or is_busy
        self.query_one("#open_folder_btn").disabled = not is_run_selected or is_busy
        self.query_one("#finetune_run_btn").disabled = not is_run_selected or is_busy or is_selection_active

        delete_btn = self.query_one("#delete_run_btn")
        if self.checked_runs:
            delete_btn.label = f"Delete {len(self.checked_runs)} Runs..."
            delete_btn.disabled = is_busy
        else:
            delete_btn.label = "Delete Run..."
            delete_btn.disabled = not is_run_selected or is_busy or is_selection_active

    @on(DataTable.HeaderSelected)
    def on_data_table_header_selected(self, event: DataTable.HeaderSelected):
        column_key = event.column_key.value
        if column_key == "sel": return
        if self.sort_by == column_key: self.sort_order = "ASC" if self.sort_order == "DESC" else "DESC"
        else: self.sort_by = column_key; self.sort_order = "DESC"
        self.refresh_runs_table(); event.stop()

    def _update_details_panel(self, run_id: Optional[str]):
        """Populates the detail panel using a clean, 4-column rich Table."""
        self.selected_run_id = run_id
        if run_id:
            self.app.ui_settings["last_selected_run_id"] = run_id

        self._update_details_panel_buttons()

        details_group = self.query_one("#run_details_group")
        if not run_id:
            details_group.add_class("-hidden")
            return

        details_group.remove_class("-hidden")
        details = self.app.view_model.metadata_manager.get_run_details(run_id)

        # Handling Active Session State
        if not details and run_id == self._active_run_id:
            grid = Table(show_header=False, show_edge=False, box=None, padding=(0, 2))
            grid.add_column("L1", style="dim", justify="right")
            grid.add_column("V1", style="bold green", justify="left")
            grid.add_row("Run ID:", str(run_id))
            grid.add_row("Status:", "ACTIVE TRAINING SESSION")
            grid.add_row("Current Score:", f"{self._active_run_metrics.get('max_score', 0.0):.1f}")
            grid.add_row("", "")
            grid.add_row("", "[dim]Full details available after completion.[/dim]")

            self.query_one("#run_details_content").update(grid)
            if self.app.current_run_output_dir: self.selected_run_path = self.app.current_run_output_dir
            return

        if not details:
            self.query_one("#run_details_content").update(f"[b]Run ID:[/b] {run_id}\n[dim]Run not found in database.[/dim]")
            return

        self.selected_run_path = details.get("output_path")
        self.post_message(self.RunSelected(self.selected_run_id, self.selected_run_path))

        term_counts_json = details.get("termination_counts_json") or "{}"
        try: term_counts = json.loads(term_counts_json)
        except: term_counts = {}
        total_eps = sum(term_counts.values())
        term_reasons_str = ", ".join(f"{k.replace('_', ' ')}: {(v/total_eps)*100:.0f}%" for k, v in term_counts.items()) if total_eps > 0 else "N/A"

        max_score = details.get("max_score")
        avg_score = details.get("avg_score_final")
        total_steps = details.get("total_env_steps")
        ts_start = details.get("timestamp_start")
        ts_end = details.get("timestamp_end")

        sps_str = "N/A"
        if ts_start and ts_end and total_steps:
            duration = ts_end - ts_start
            if duration > 0:
                sps_str = f"{total_steps / duration:.1f}"

        algo_str = "N/A"
        arch_str = "N/A"
        vision_str = "N/A"
        curr_str = "Disabled"

        if self.selected_run_path and os.path.exists(os.path.join(self.selected_run_path, "run_config_resolved.json")):
            try:
                with open(os.path.join(self.selected_run_path, "run_config_resolved.json"), 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
                    algo_str = cfg.get("agent", {}).get("algorithm", "N/A")
                    arch_str = cfg.get("agent", {}).get("network", "N/A")

                    perc = cfg.get("agent", {}).get("perception", [])
                    v_types =[p.get("type", "") for p in perc]
                    if "GridAsImage-v1" in v_types: vision_str = "CNN (Image)"
                    elif "FeatureScalingWrapper-v1" in v_types: vision_str = "Vector (Feature Scaler)"
                    else: vision_str = "Vector (MLP)"

                    if cfg.get("training", {}).get("curriculum", {}).get("enabled", False):
                        curr_str = "Active"
            except Exception: pass

        grid = Table(show_header=False, show_edge=False, box=None, padding=(0, 2))
        grid.add_column("L1", style="dim", justify="right")
        grid.add_column("V1", style="bold white", justify="left")
        grid.add_column("L2", style="dim", justify="right")
        grid.add_column("V2", style="bold white", justify="left")

        grid.add_row("Run ID:", str(details.get('run_id', 'N/A')), "Max Score:", str(max_score if max_score is not None else 'N/A'))
        grid.add_row("Preset:", str(details.get('preset_name', 'N/A')), "Avg Score:", str(avg_score if avg_score is not None else 'N/A'))
        grid.add_row("Algorithm:", f"{algo_str} [dim]({arch_str})[/dim]", "Total Steps:", str(total_steps if total_steps is not None else 'N/A'))
        grid.add_row("Perception:", vision_str, "Steps/Sec:", sps_str)
        grid.add_row("Curriculum:", curr_str, "Terminations:", term_reasons_str)

        self.query_one("#run_details_content").update(grid)

    @on(Input.Changed)
    @on(Input.Submitted)
    def on_input_event(self, event: "Input.Changed | Input.Submitted"):
        if event.input.id in["run_search_input", "max_score_filter_input", "min_score_filter_input"]:
            self.refresh_runs_table()

    async def _handle_clean_orphans(self):
        result = await self.app.push_screen_wait(CleanOrphansDialog())
        if result:
            self.app.workspace_service.execute_action(action_id="clean_orphans")

    async def _handle_delete_run(self):
        target_runs = list(self.checked_runs) if self.checked_runs else[self.selected_run_id]
        if not target_runs or not target_runs[0]: return

        result = await self.app.push_screen_wait(DeleteRunDialog(len(target_runs)))
        if result:
            proceed, delete_disk = result
            if proceed:
                self.app.workspace_service.execute_action(
                    action_id="delete_runs",
                    params={"run_ids": target_runs, "delete_from_disk": delete_disk}
                )
                self.checked_runs.clear()

    async def _handle_finetune_run(self):
        if not self.selected_run_id or not self.selected_run_path: return
        chkpt_base = os.path.join(self.selected_run_path, "checkpoints")
        if not os.path.isdir(chkpt_base) or not os.listdir(chkpt_base):
            self.app.notify(f"No checkpoints found for run '{self.selected_run_id}'.", severity="error"); return
        final_chkpt =[d for d in os.listdir(chkpt_base) if d.endswith("_final")]
        checkpoint_path = os.path.join(chkpt_base, final_chkpt[0]) if final_chkpt else max([os.path.join(chkpt_base, d) for d in os.listdir(chkpt_base)], key=os.path.getmtime)
        success, error_msg = self.app.view_model.prepare_run_for_continuation(checkpoint_path, self.selected_run_id)
        if success: self.post_message(SetupFinetuneUI(base_run_id=self.selected_run_id))
        else: self.app.notify(f"Failed to prepare run: {error_msg}", severity="error")

    @on(Button.Pressed)
    def on_button_pressed(self, event: Button.Pressed):
        if self.app.workspace_busy: return
        if event.button.id == "finetune_run_btn": self.run_worker(self._handle_finetune_run, exclusive=True); return
        action_map = {"sync_runs_btn": "sync_runs", "open_folder_btn": "open_run_folder", "load_config_btn": "load_config_from_run"}
        if event.button.id in action_map:
            self.app.workspace_service.execute_action(action_id=action_map[event.button.id], params={"path": self.selected_run_path, "run_id": self.selected_run_id})
        elif event.button.id == "clean_orphans_btn": self.run_worker(self._handle_clean_orphans, exclusive=True)
        elif event.button.id == "delete_run_btn": self.run_worker(self._handle_delete_run, exclusive=True)
        elif event.button.id == "select_all_btn": self._handle_select_all()
        elif event.button.id == "deselect_all_btn": self._handle_deselect_all()
