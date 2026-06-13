# apps/tui/tabs/benchmark_hub_tab.py
import os
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple

from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import Static, DataTable, Button, Label
from textual.message import Message
from textual import on
from textual.reactive import reactive
from rich.text import Text

from ..ui.messages import BenchmarkUpdate, BenchmarkCompleted
from ..widgets.modal_dialogs import ConfirmationDialog, FileSelectionDialog, InputDialog
from ..services.benchmark_service import BenchmarkService
from src.utils.benchmark_manager import BenchmarkManager
from ..widgets.compact_controls import CompactToggle

# --- Child Panel Widgets ---

class BenchmarkSetup(Vertical):
    def compose(self) -> ComposeResult:
        self.border_title = "Benchmark Setup"
        yield Button("Select Preset...", id="btn_select_preset")
        yield Static("Preset: None", id="preset_display")
        yield CompactToggle("GPU Device", initial_value=True, id="bench_device_toggle")
        yield CompactToggle("Mixed Precision", initial_value=False, id="bench_precision_toggle")

class BenchmarkDashboard(Vertical):
    def compose(self) -> ComposeResult:
        self.border_title = "Live Dashboard & Results"
        yield DataTable(id="benchmark_dashboard_table")
    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_column("Parameter", width=20)
        table.add_column("Value / Live Metric")
    def show_final_results(self, final_metrics: Dict[str, Any]):
        table = self.query_one(DataTable)
        table.add_row(Text("---", style="dim"), Text("---", style="dim"))
        table.add_row("Final Avg. SPS", f"{final_metrics.get('avg_steps_per_sec', 0.0):.2f}")
        duration = final_metrics.get("total_duration", 0)
        table.add_row("Total Duration", f"{duration:.2f}s")

class BenchmarkControls(Horizontal):
    def compose(self) -> ComposeResult:
        yield Button("Run Benchmark", variant="success", id="btn_run_benchmark", disabled=True)
        yield Button("Abort Benchmark", variant="error", id="btn_abort_benchmark", disabled=True)
        yield Button("Save Result", variant="primary", id="btn_save_result", disabled=True)

class ResultsBrowser(Vertical):
    def compose(self) -> ComposeResult:
        self.border_title = "Saved Benchmark Results (Select a row to set as Reference)"
        yield DataTable(id="results_management_table", cursor_type="row")

# --- Main Tab Implementation ---

class BenchmarkHubTab(Vertical):
    is_running = reactive(False)

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.benchmark_manager = BenchmarkManager()
        self.current_run_config: Optional[Dict[str, Any]] = None
        self.current_run_final_metrics: Optional[Dict[str, Any]] = None
        self.reference_result: Optional[Dict[str, Any]] = None
        self.selected_preset_name: Optional[str] = None
        self.benchmark_service = BenchmarkService(self.app)
        self._selected_preset_path: Optional[str] = None

    def compose(self) -> ComposeResult:
        yield BenchmarkSetup(id="benchmark_setup_panel")
        yield BenchmarkDashboard(id="benchmark_dashboard_panel")
        yield BenchmarkControls(id="benchmark_controls_panel")
        yield ResultsBrowser(id="benchmark_results_panel")

    def on_mount(self) -> None:
        results_table = self.query_one(ResultsBrowser).query_one(DataTable)
        results_table.add_column("Result ID")
        results_table.add_column("Date")
        results_table.add_column("Preset")
        results_table.add_column("Device")
        results_table.add_column(Text("Avg. SPS", justify="right"))
        results_table.add_column(Text("Del", justify="center"), key="delete")
        self._refresh_saved_results()

    def watch_is_running(self, is_running: bool) -> None:
        self.query_one(BenchmarkSetup).disabled = is_running
        self.query_one(ResultsBrowser).disabled = is_running
        self.query_one("#btn_run_benchmark").disabled = is_running or not self.selected_preset_name
        self.query_one("#btn_abort_benchmark").disabled = not is_running
        self.query_one("#btn_save_result").disabled = True

    def _refresh_saved_results(self):
        table = self.query_one(ResultsBrowser).query_one(DataTable)
        table.clear()
        results = self.benchmark_manager.list_results()

        for res in results:
            config = res.get("config", {})
            ts = res.get("timestamp", 0)
            date_str = datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M') if ts else "N/A"
            sps = res.get("final_metrics", {}).get("avg_steps_per_sec", 0.0)
            preset_name = config.get("preset_name", "N/A")
            device = config.get("device", "N/A")

            row_style = ""
            if self.reference_result:
                is_ref = res["result_id"] == self.reference_result["result_id"]
                ref_config = self.reference_result.get("config", {})
                is_comparable = preset_name == ref_config.get("preset_name")
                if is_ref:
                    row_style = "on #3A3D99"
                elif is_comparable:
                    row_style = "on #2A2D50"

            table.add_row(
                Text(res["result_id"], style=row_style),
                Text(date_str, style=row_style),
                Text(preset_name, style=row_style),
                Text(device.upper(), style=row_style),
                Text(f"{sps:.2f}", style=row_style),
                Text("🗑️", justify="center", style=row_style),
                key=res["result_id"]
            )

    @on(Button.Pressed)
    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "btn_run_benchmark":
            self.run_worker(self._launch_benchmark, exclusive=True)
        elif event.button.id == "btn_abort_benchmark":
            self.benchmark_service.abort_benchmark()
        elif event.button.id == "btn_save_result":
            self._save_benchmark_result()
        elif event.button.id == "btn_select_preset":
            self.run_worker(self._handle_preset_selection, exclusive=True)

    @on(DataTable.RowSelected, "#results_management_table")
    def on_results_row_selected(self, event: DataTable.RowSelected):
        result_id = event.row_key.value
        if self.reference_result and self.reference_result["result_id"] == result_id:
            self.reference_result = None
            self.app.notify("Reference result cleared.")
        else:
            self.reference_result = self.benchmark_manager.load_result(result_id)
            self.app.notify(f"Loaded '{result_id}' as reference.")
        self._refresh_saved_results()

    @on(DataTable.CellSelected, "#results_management_table")
    async def on_results_cell_selected(self, event: DataTable.CellSelected):
        if self.is_running or not event.column_key or event.column_key.value != "delete": return
        result_id = event.row_key.value
        if result_id and await self.app.push_screen_wait(ConfirmationDialog(f"Delete benchmark result '{result_id}'?")):
            if self.benchmark_manager.delete_result(result_id):
                self.app.notify(f"Deleted {result_id}.")
                if self.reference_result and self.reference_result.get("result_id") == result_id:
                    self.reference_result = None
                self._refresh_saved_results()

    async def _handle_preset_selection(self):
        self.app.view_model.metadata_manager.rescan_presets()

        selected_path = await self.app.push_screen_wait(FileSelectionDialog("Select a Benchmark Preset...", "configs", extension=".yaml"))
        if selected_path:
            preset_name = os.path.basename(selected_path)

            if not os.path.exists(selected_path):
                 self.app.notify("Selected file no longer exists.", severity="error"); return

            self._selected_preset_path = selected_path
            self.selected_preset_name = preset_name
            self.query_one("#preset_display").update(f"Preset: {self.selected_preset_name}")
            self.query_one("#btn_run_benchmark").disabled = False

    def _set_device_display(self, device_str: str, precision_str: str):
        """Queries the DataTable locally to perform the update after refresh."""
        try:
            dashboard_table = self.query_one(BenchmarkDashboard).query_one(DataTable)
            dashboard_table.update_cell("device", 1, Text(f"{device_str}{precision_str}"))
        except KeyError:
            # Catch CellDoesNotExist, which can still happen if the race is tight
            pass

    async def _launch_benchmark(self):
        if not self._selected_preset_path:
            self.app.notify("Please select a Test Preset first.", severity="error"); return

        success, error_msg = self.app.view_model.load_config_from_path(self._selected_preset_path)

        if not success:
            self.app.notify(f"Config Validation Failed: {error_msg}", severity="error", timeout=15)
            self.is_running = False
            return

        import tempfile
        import yaml
        final_config = self.app.view_model.live_config_dict

        original_episodes = self.app.view_model._get_nested_dict(self.app.view_model._last_saved_config_dict, "training.num_episodes")
        if original_episodes is not None and isinstance(original_episodes, int):
            final_config.setdefault("training", {})["num_episodes"] = original_episodes

        final_config["metadata"]["run_name_prefix"] = "benchmark_run"

        self.current_run_config = {
            "preset_name": os.path.basename(self._selected_preset_path),
            "device": "gpu" if self.query_one("#bench_device_toggle").value else "cpu",
            "mixed_precision": self.query_one("#bench_precision_toggle").value,
            "timestamp": datetime.now().timestamp()
        }

        device_str = self.current_run_config["device"].upper()
        precision_str = " (MP)" if self.current_run_config["mixed_precision"] else ""

        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as tmp:
            yaml.dump(final_config, tmp, sort_keys=False)
            temp_config_path = tmp.name

        self.is_running = True
        dashboard_table = self.query_one(BenchmarkDashboard).query_one(DataTable)
        dashboard_table.clear()

        # All dashboard rows are added with their calculated values on initialization.
        dashboard_table.add_row("Status", Text("Starting...", style="yellow"), key="status")
        dashboard_table.add_row("Warmup", "N/A", key="warmup")
        dashboard_table.add_row("Steps/Sec", "N/A", key="sps")
        dashboard_table.add_row("Device/Precision", Text(f"{device_str}{precision_str}"), key="device")

        self.current_run_final_metrics = None

        import sys
        command = [sys.executable, "-m", "src.main_cli", "train", "--config", temp_config_path]
        if self.current_run_config["device"] == "cpu": command.extend(["--device", "cpu"])
        if self.current_run_config["mixed_precision"]: command.append("--mixed-precision")

        await self.benchmark_service.run_benchmark(self.current_run_config)

        if os.path.exists(temp_config_path):
            os.remove(temp_config_path)

    @on(BenchmarkUpdate)
    def on_benchmark_update(self, message: BenchmarkUpdate):
        stats = message.payload
        table = self.query_one(BenchmarkDashboard).query_one(DataTable)

        if "warmup_progress" in stats:
            progress = stats['warmup_progress']
            total = stats['warmup_total']
            percent = (progress / total) * 100 if total > 0 else 0
            table.update_cell("warmup", 1, f"{progress} / {total} ({percent:.1f}%)")
            table.update_cell("status", 1, Text("Warming up buffer...", style="yellow"))
            return

        if "steps_per_sec" in stats:
            sps = stats["steps_per_sec"]
            sps_text = Text(f"{sps:.2f}")
            if self.reference_result and self.reference_result.get("config", {}).get("preset_name") == self.current_run_config["preset_name"]:
                ref_sps = self.reference_result.get("final_metrics", {}).get("avg_steps_per_sec", 0.0)
                if ref_sps > 0:
                    diff = ((sps - ref_sps) / ref_sps) * 100
                    style = "green" if diff >= 0 else "red"
                    sps_text.append(f" ({diff:+.1f}%)", style=style)
            table.update_cell("sps", 1, sps_text)
            return

        if 'episode_current' in stats:
            ep_str = f"Running... (Ep {stats.get('episode_current', 0)}/{stats.get('episode_total', 0)})"
            table.update_cell("status", 1, Text(ep_str, style="yellow"))
            try:
                if "Warming" not in table.get_cell("warmup", 1).plain and "N/A" in table.get_cell("warmup", 1).plain:
                     table.update_cell("warmup", 1, Text("Complete", style="green"))
            except KeyError:
                 pass

    @on(BenchmarkCompleted)
    def on_benchmark_completed(self, message: BenchmarkCompleted):
        self.is_running = False
        dashboard_table = self.query_one(BenchmarkDashboard).query_one(DataTable)
        if message.success:
            dashboard_table.update_cell("status", 1, Text("Finished", style="green"))
            self.current_run_final_metrics = message.final_metrics
            if self.current_run_final_metrics:
                self.query_one(BenchmarkDashboard).show_final_results(self.current_run_final_metrics)
                self.query_one("#btn_save_result").disabled = False
        else:
            dashboard_table.update_cell("status", 1, Text("Failed", style="red"))

    def _save_benchmark_result(self):
        if self.current_run_config and self.current_run_final_metrics:
            data_to_save = {"config": self.current_run_config, "final_metrics": self.current_run_final_metrics, "timestamp": self.current_run_config.get("timestamp")}
            result_id = self.benchmark_manager.save_result(data_to_save)
            self.app.notify(f"Benchmark result saved as '{result_id}'.")
            self._refresh_saved_results()
            self.query_one("#btn_save_result").disabled = True
        else:
            self.app.notify("No completed benchmark data to save.", severity="warning")
