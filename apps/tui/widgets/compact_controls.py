# apps/tui/widgets/compact_controls.py

from typing import List, Tuple, Any, Optional

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Label, Static, DataTable
from textual.message import Message
from textual.reactive import reactive
from rich.text import Text

class CompactSelect(Horizontal):
    """A one-line-tall select widget using DataTable headers as buttons."""
    class Changed(Message):
        def __init__(self, control: 'CompactSelect', value: Any):
            super().__init__(); self.compact_control = control; self.value = value

    value = reactive(None)

    def __init__(self, label: str, options: List[Tuple[str, Any]], initial_value: Any = None, **kwargs):
        super().__init__(**kwargs)
        self.label_text = label
        self.options = options
        self._initial_value = initial_value

    def on_mount(self) -> None:
        self.value = self._initial_value
        self._update_header_styles()

    def compose(self) -> ComposeResult:
        yield Label(self.label_text)
        yield DataTable(id="compact_select_table")

    def _update_header_styles(self):
        table = self.query_one(DataTable)
        table.clear(columns=True)
        for display, value in self.options:
            style = "bold on primary" if value == self.value else ""
            label = Text(f"✓ {display}" if value == self.value else display, style=style)
            table.add_column(label, key=str(value))

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected):
        self.value = event.column_key.value

    def watch_value(self, new_value: Any) -> None:
        if self.is_mounted:
            self._update_header_styles()
            self.post_message(self.Changed(self, new_value))

class CompactToggle(Horizontal):
    """A one-line-tall toggle widget using DataTable headers."""
    class Changed(Message):
        def __init__(self, control: 'CompactToggle', value: bool):
            super().__init__(); self.compact_control = control; self.value = value

    value = reactive(False)

    def __init__(self, label: str, initial_value: bool = False, **kwargs):
        super().__init__(**kwargs)
        self.label_text = label
        self._initial_value = initial_value

    def on_mount(self) -> None:
        self.value = self._initial_value
        self._update_header_styles()

    def compose(self) -> ComposeResult:
        yield Label(self.label_text)
        yield DataTable(id="compact_toggle_table")

    def _update_header_styles(self):
        table = self.query_one(DataTable)
        table.clear(columns=True)
        off_style = "bold on primary" if not self.value else ""
        on_style = "bold on primary" if self.value else ""
        table.add_column(Text("✓ Off" if not self.value else "Off", style=off_style), key="False")
        table.add_column(Text("✓ On" if self.value else "On", style=on_style), key="True")

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected):
        self.value = event.column_key.value == "True"

    def watch_value(self, new_value: bool) -> None:
        if self.is_mounted:
            self._update_header_styles()
            self.post_message(self.Changed(self, new_value))
