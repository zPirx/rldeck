# apps/tui/tabs/arena/checkpoint_selector.py
import re
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import DataTable
from textual.message import Message
from typing import List, Dict, Any, Optional
from rich.text import Text

class CheckpointSelector(Vertical):
    """A DataTable widget for browsing and selecting agent checkpoints with sorting."""

    class CheckpointSelected(Message):
        def __init__(self, agent_path: Optional[str]):
            super().__init__()
            self.agent_path = agent_path

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.agents_data: List[Dict[str, Any]] = []
        self.selected_path: Optional[str] = None
        self.sort_by = "timestamp"
        self.sort_order = "DESC"

    def compose(self) -> ComposeResult:
        yield DataTable(id="checkpoint_table", cursor_type="row")

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_column("✓", key="sel", width=2)
        table.add_column("Run ID", key="short_id", width=5)
        table.add_column("Grid", key="grid", width=6)
        table.add_column("Algo", key="algo", width=8)
        table.add_column("Ep", key="episodes", width=5)
        table.add_column("Max Sc", key="max_score", width=6)
        table.add_column("Avg Sc", key="avg_score", width=6)

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected):
        column_key = event.column_key.value
        if not column_key or column_key == "sel":
            return

        if self.sort_by == column_key:
            self.sort_order = "ASC" if self.sort_order == "DESC" else "DESC"
        else:
            self.sort_by = column_key
            self.sort_order = "DESC"

        self.populate_table(self.agents_data) # Re-sort and re-populate

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        path = event.row_key.value
        self.selected_path = None if self.selected_path == path else path
        self.post_message(self.CheckpointSelected(self.selected_path))
        self._update_selection_markers()

    def _update_selection_markers(self):
        table = self.query_one(DataTable)
        for row_key_obj in table.rows:
            row_key = row_key_obj.value
            is_selected = (row_key == self.selected_path)
            table.update_cell(row_key, "sel", "✓" if is_selected else "")

    def populate_table(self, agents_data: List[Dict[str, Any]]):
        self.agents_data = agents_data

        # Sort the data in-memory before displaying
        self.agents_data.sort(
            key=lambda x: x.get(self.sort_by, 0) or 0, # Handle None values in sorting
            reverse=(self.sort_order == "DESC")
        )

        table = self.query_one(DataTable)
        table.clear()
        self.selected_path = None # Clear selection on refresh

        for column in table.columns.values():
            label_text = column.label.plain.replace(" ↓", "").replace(" ↑", "")
            if column.key == self.sort_by:
                arrow = "↓" if self.sort_order == "DESC" else "↑"
                column.label = Text(f"{label_text} {arrow}")
            else:
                column.label = Text(label_text)

        for agent in self.agents_data:
            episodes_str = "N/A"
            match = re.search(r'ep(\d+)', agent["checkpoint_name"])
            if match:
                episodes_str = f"{int(match.group(1))}"

            max_score = agent.get("max_score")
            avg_score = agent.get("avg_score")
            max_score_str = f"{max_score:.1f}" if max_score is not None else "N/A"
            avg_score_str = f"{avg_score:.1f}" if avg_score is not None else "N/A"

            table.add_row(
                "",
                agent["short_id"],
                agent["grid"],
                agent["algo"],
                episodes_str,
                max_score_str,
                avg_score_str,
                key=agent["path"]
            )
        self._update_selection_markers()
