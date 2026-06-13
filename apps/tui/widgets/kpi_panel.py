# apps/tui/widgets/kpi_panel.py
from typing import Dict, Any
from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Static
from textual.containers import Vertical

class KPIWidget(Widget):
    DEFAULT_CSS = """
    KPIWidget { layout: horizontal; height: 1; width: 100%; padding: 0 1; }
    .kpi-label { width: 1fr; content-align: left middle; color: $text-muted; }
    .kpi-value { width: auto; min-width: 10; content-align: right middle; text-style: bold; }
    """
    def __init__(self, label: str, **kwargs):
        super().__init__(**kwargs)
        self._label = label
    def compose(self) -> ComposeResult:
        yield Static(self._label, classes="kpi-label")
        yield Static("N/A", classes="kpi-value")
    def update_value(self, value: Any, format_spec: str = "") -> None:
        val_widget = self.query_one(".kpi-value", Static)
        if format_spec and isinstance(value, (int, float)):
            val_widget.update(f"{value:{format_spec}}")
        else:
            val_widget.update(str(value))
    def reset(self): self.query_one(".kpi-value", Static).update("N/A")

class KPIPanel(Vertical):
    def compose(self) -> ComposeResult:
        self.border_title = "Key Performance Indicators"
        yield KPIWidget("Avg Score (100)", id="kpi-avg-score")
        yield KPIWidget("Score Δ", id="kpi-score-delta")
        yield KPIWidget("Score / 1k Steps", id="kpi-sample-efficiency")
        yield KPIWidget("Avg Steps (100)", id="kpi-avg-steps")
        yield KPIWidget("Avg Loss (100)", id="kpi-avg-loss")
        yield KPIWidget("Current Epsilon", id="kpi-epsilon")
        yield KPIWidget("Steps / Sec", id="kpi-steps-per-sec")
        yield KPIWidget("Death Ratio", id="kpi-death-ratio")
        yield KPIWidget("Best (Run)", id="kpi-best-score-run")
        yield KPIWidget("Best (All Time)", id="kpi-best-score-alltime")
        yield KPIWidget("Time Since Best", id="kpi-time-since-best")

    def update_metrics(self, stats: Dict[str, Any]) -> None:
        self.query_one("#kpi-avg-score", KPIWidget).update_value(stats.get('avg_score_100', 0), ".2f")
        self.query_one("#kpi-score-delta", KPIWidget).update_value(stats.get('score_delta', 0), "+.2f")
        self.query_one("#kpi-sample-efficiency", KPIWidget).update_value(stats.get('sample_efficiency', 0), ".1f")
        self.query_one("#kpi-avg-steps", KPIWidget).update_value(stats.get('avg_steps_100', 0), ".0f")
        self.query_one("#kpi-avg-loss", KPIWidget).update_value(stats.get('avg_loss_100', 0), ".4f")

        eps = stats.get('epsilon')
        self.query_one("#kpi-epsilon", KPIWidget).update_value(f"{eps:.3f}" if isinstance(eps, (int, float)) else "N/A")

        sps = stats.get('steps_per_sec') or self.app.process_manager.get_steps_per_sec()
        self.query_one("#kpi-steps-per-sec", KPIWidget).update_value(sps, ".1f")

        try:
            r = self.app.process_manager.get_termination_ratios()
            # FIX: Added Timeout (T) to the ratio
            self.query_one("#kpi-death-ratio", KPIWidget).update_value(f"W:{r['wall']:.0f}% S:{r['self']:.0f}% T:{r['timeout']:.0f}%")
        except: pass

        self.query_one("#kpi-best-score-run", KPIWidget).update_value(stats.get('max_score_run', 0), ".0f")
        self.query_one("#kpi-time-since-best", KPIWidget).update_value(stats.get('time_since_best_str', 'N/A'))

    def reset_all(self):
        for kpi in self.query(KPIWidget): kpi.reset()
