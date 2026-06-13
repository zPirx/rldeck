# apps/tui/tabs/live_session_tab.py
import time
import os
import sys
import subprocess
from typing import Dict, Any, Optional

from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal, VerticalScroll
from textual.widgets import ProgressBar, Static, RichLog
from textual.css.query import NoMatches
from textual.reactive import reactive
from textual.message import Message
from textual.binding import Binding

from apps.tui.widgets.kpi_panel import KPIPanel, KPIWidget
from apps.tui.widgets.metrics_plot import MetricsPlot
from apps.tui.widgets.plot_controls import PlotControls
from apps.tui.widgets.action_controls import ActionControls
from apps.tui.widgets.live_tuning_controls import LiveTuningControls, TuningInput
from apps.tui.ui.messages import StatusUpdate, MetricUpdate, ProcessExited, HighScoreAchieved

class RequestContinueRun(Message):
    def __init__(self, new_total_episodes: int):
        super().__init__(); self.new_total_episodes = new_total_episodes

class LiveSessionTab(Vertical):
    BINDINGS =[Binding("ctrl+p", "launch_plotter", "Open External Plotter")]
    run_status = reactive("IDLE")
    warmup_progress = reactive(0)
    warmup_total = reactive(1)

    def __init__(self, **kwargs):
        super().__init__(**kwargs); self.can_focus = True
        self.best_score_run = -float('inf'); self.time_of_last_highscore = 0.0; self._run_start_time: float = 0.0

    def compose(self) -> ComposeResult:
        with Vertical(id="live-session-placeholder"):
            yield Static("No active training session.", classes="placeholder-message")
        with Vertical(id="live-session-container", classes="-hidden"):
            with Horizontal(id="run-info-header-container"):
                yield Static("Run: N/A", id="run-name-display")
                yield Static("Status: IDLE", id="run-status-header")
            with Horizontal(id="main-and-sidebar-container"):
                with Vertical(id="main-monitoring-area"):
                    with Horizontal(id="progress-bar-container"):
                        yield Static("Elapsed: N/A", id="elapsed-time-label")
                        yield ProgressBar(id="episode-progress-bar", total=100, show_eta=False)
                        yield Static("ETA: N/A", id="remaining-time-label")
                    yield MetricsPlot(id="metrics_plot")
                    yield PlotControls(id="plot-controls-bar")
                    with Vertical(id="log-section") as vs:
                        vs.border_title = "Condensed Log"; yield RichLog(id="condensed-log", highlight=True, markup=True, wrap=True)
                with Vertical(id="control-sidebar"):
                    with VerticalScroll(id="scrollable-controls"):
                        yield KPIPanel(id="kpi_panel_widget")
                        yield LiveTuningControls(id="live_tuning_widget")
                        yield ActionControls(id="action_controls_widget")

    def on_mount(self):
        self._set_session_active(False)
        self.query_one(ActionControls).set_run_active_state(False)

        saved_vis = self.app.ui_settings.get("plot_visibility")
        if saved_vis:
            self.query_one(PlotControls).set_visibility(saved_vis)
            self.query_one(MetricsPlot).update_visibility(saved_vis)

    def on_metric_update(self, message: MetricUpdate) -> None:
        if self.query_one("#live-session-container").has_class("-hidden"): self._set_session_active(True)
        if self.run_status == "WARMUP": return
        stats = message.payload.model_dump()
        if self.run_status != "RUNNING":
            self.run_status = "RUNNING"
            if self._run_start_time == 0.0: self._run_start_time = time.monotonic()
        if self._run_start_time > 0.0:
            elap = int(time.monotonic() - self._run_start_time)
            m, s = divmod(elap, 60); h, m = divmod(m, 60)
            self.query_one("#elapsed-time-label").update(f"Elapsed: {h}h {m:02d}m" if h > 0 else f"Elapsed: {m}m {s:02d}s")
        if stats.get('max_score_run', 0.0) > self.best_score_run:
            self.best_score_run = stats.get('max_score_run', 0.0); self.time_of_last_highscore = time.monotonic()
            stats['time_since_best_str'] = "0s"
        elif self.time_of_last_highscore > 0:
            diff = int(time.monotonic() - self.time_of_last_highscore)
            stats['time_since_best_str'] = f"{diff}s" if diff < 60 else f"{diff // 60}m {diff % 60}s"

        self.query_one("#episode-progress-bar", ProgressBar).update(total=stats.get("episode_total", 100), progress=stats.get("episode_current", 0))
        self.query_one(KPIPanel).update_metrics(stats)

        tuning_ctrl = self.query_one(LiveTuningControls)
        tuning_ctrl.update_progress(stats.get("episode_current", 0), stats.get("episode_total", 0))
        tuning_ctrl.update_curriculum_display(stats.get("curriculum_stage"), stats.get("curriculum_start_length"))

        plot = self.query_one(MetricsPlot); plot.add_data_point(stats)
        plot.update_visibility(self.query_one(PlotControls).get_visibility())
        try: self.query_one("#remaining-time-label").update(f"ETA: {stats.get('eta_str', 'N/A')}")
        except NoMatches: pass

    def on_live_tuning_controls_tuning_update_requested(self, msg: LiveTuningControls.TuningUpdateRequested):
        cmd = "set_episodes" if msg.target == "total_episodes" else "update_live_hyperparameter"
        self.app.send_ipc_command({"command": cmd, "target": msg.target, "value": msg.value})
        self.app.notify(f"Update Sent: {msg.target} = {msg.value}")

    def set_run_name(self, run_name: Optional[str]):
        try: self.query_one("#run-name-display", Static).update(f"Run: [b]{run_name}[/b]" if run_name else "Run: N/A")
        except: pass

    # Action Handlers
    def on_action_controls_launch_plotter(self, message: ActionControls.LaunchPlotter): self.app.action_launch_external_plotter()
    def on_action_controls_finish_run(self, message: ActionControls.FinishRun): self.app.process_manager.stop_training(reason="completed")
    def on_action_controls_interrupt_run(self, message: ActionControls.InterruptRun): self.app.process_manager.stop_training(reason="interrupted")

    def on_action_controls_save_summary_log(self, message: ActionControls.SaveSummaryLog):
        self.app.send_ipc_command({"command": "request_save_summary"})
        self.app.notify("Requested mid-training summary save.", title="Summary Request Sent")

    def on_plot_controls_visibility_changed(self, message: PlotControls.VisibilityChanged):
        visibility = self.query_one(PlotControls).get_visibility()
        self.query_one(MetricsPlot).update_visibility(visibility)
        self.app.ui_settings['plot_visibility'] = visibility

    def on_status_update(self, message: StatusUpdate):
        p = message.payload
        if p.status == "warmup":
            self.run_status = "WARMUP"
            self.query_one("#episode-progress-bar", ProgressBar).update(total=p.total, progress=p.progress)
            self.query_one("#run-status-header").update(f"Status: [yellow]WARMUP ({p.progress}/{p.total})[/]")
        elif p.status == "warmup_complete": self.run_status = "RUNNING"
        elif p.status == "finished": self.run_status = "COMPLETED"
        if p.message and p.status != "running": self.add_condensed_log_line(f"[cyan]SYSTEM:[/] {p.message}")
        self._update_status_display()

    def on_process_exited(self, message: ProcessExited):
        can_continue = (message.reason == "completed") and not message.error
        self.set_run_completed(can_continue=can_continue, error=message.error)
        color = "red" if message.error else "bright_green"
        self.add_condensed_log_line(f"[bold {color}]PROCESS EXITED ({message.reason.upper()})[/]")

    def add_condensed_log_line(self, line: str):
        try: self.query_one("#condensed-log", RichLog).write(line)
        except NoMatches: pass

    def set_active(self, active: bool, is_marl: bool = False):
        self._set_session_active(active)
        self.query_one(LiveTuningControls).set_controls_disabled(not active)
        if active:
            self.reset_view()
            self._run_start_time = time.monotonic()
            self.run_status = "STARTING"
            self.query_one(ActionControls).set_run_active_state(True)

            # Fetch Global High Score and push to KPI Panel
            game_name = getattr(self.app, "game_name", "snake")
            global_high = self.app.workspace_service.load_high_score(game_name)
            try:
                self.query_one("#kpi-best-score-alltime", KPIWidget).update_value(global_high, ".0f")
            except NoMatches: pass

            tuning_ctrls = self.query_one(LiveTuningControls)
            tuning_ctrls.set_controls_disabled(False)
            tuning_ctrls.sync_placeholders_with_config()

        else:
            self.run_status = "IDLE"
            self.query_one(ActionControls).set_run_completed_state(can_continue=False)

    def reset_view(self):
        self.best_score_run = -float('inf'); self._run_start_time = 0.0
        self.query_one(KPIPanel).reset_all(); self.query_one(MetricsPlot).reset_plot(False); self.query_one("#condensed-log", RichLog).clear()

    def set_run_completed(self, can_continue: bool, error: bool = False):
        self.run_status = "ERROR" if error else "COMPLETED"
        self.query_one(ActionControls).set_run_completed_state(can_continue); self.query_one(LiveTuningControls).set_controls_disabled(True)

    def _set_session_active(self, active: bool):
        self.query_one("#live-session-container").set_class(not active, "-hidden"); self.query_one("#live-session-placeholder").set_class(active, "-hidden")

    def _update_status_display(self):
        color = {"IDLE": "gray", "WARMUP": "yellow", "RUNNING": "green", "COMPLETED": "bright_green", "ERROR": "red"}.get(self.run_status, "white")
        try: self.query_one("#run-status-header").update(f"Status:[{color}]{self.run_status}[/]")
        except: pass
