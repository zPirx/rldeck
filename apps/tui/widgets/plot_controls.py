# apps/tui/widgets/plot_controls.py
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import DataTable
from textual.message import Message
from rich.text import Text

class PlotControls(Horizontal):
    """A compact, single-line horizontal toggle row for plot series."""
    class VisibilityChanged(Message): pass

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Default state
        self.series = {
            "score": {"label": "Score", "active": False},
            "avg_score": {"label": "Avg Sc.", "active": True},
            "loss": {"label": "Loss", "active": False},
            "steps": {"label": "Steps", "active": False}
        }

    def compose(self) -> ComposeResult:
        yield DataTable(id="plot-controls-table")

    def on_mount(self) -> None:
        self._update_table()

    def _update_table(self):
        table = self.query_one(DataTable)
        table.clear(columns=True)
        columns = []
        for key, data in self.series.items():
            style = "bold on primary" if data["active"] else ""
            label = Text(f"✓ {data['label']}" if data["active"] else data["label"], style=style)
            columns.append(label)
        table.add_columns(*columns)

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected):
        keys = list(self.series.keys())
        key = keys[event.column_index]
        # Toggle state
        self.series[key]["active"] = not self.series[key]["active"]
        self._update_table()
        self.post_message(self.VisibilityChanged())

    def get_visibility(self) -> dict:
        return {k: v["active"] for k, v in self.series.items()}

    def set_visibility(self, vis: dict):
        """Update internal dictionary and refresh the visual table."""
        if not vis or not isinstance(vis, dict): return
        for k, v in vis.items():
            if k in self.series:
                self.series[k]["active"] = bool(v)
        if self.is_mounted:
            self._update_table()

    def reset(self):
        self.set_visibility({"score": False, "avg_score": True, "loss": False, "steps": False})
