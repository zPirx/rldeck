# apps/tui/widgets/delete_live_view_controls.py
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Select, DataTable
from textual.message import Message
from rich.text import Text

class LiveViewControls(Horizontal):
    """A control bar for the live view, including FPS selection and a save button."""

    class SaveVideoRequested(Message):
        """Posted when the save video button is clicked."""
        pass

    DEFAULT_CSS = """
    LiveViewControls {
        display: none; /* Hidden by default */
        height: 3;
        align: center middle;
        padding: 0 1;
        margin-bottom: 1;
    }
    LiveViewControls.visible {
        display: block; /* Shown when active */
    }
    #training_fps_select {
        width: 1fr;
        height: 1;
        border: none;
        padding: 0;
        background: $surface-darken-1;
    }
    #training_fps_select > SelectCurrent {
        height: 1;
        padding: 0 1;
        border: none;
    }
    #save-video-button-container {
        width: auto;
        height: 100%;
        padding-left: 2;
        align: center middle;
    }
    #save-video-button {
        height: 1;
        border: none;
        background: transparent;
    }
    #save-video-button .datatable--header {
        background: transparent;
        text-style: bold;
    }
    #save-video-button .datatable--header-cell {
        background: $warning-darken-2;
        border-right: none;
        padding: 0 1;
    }
    #save-video-button .datatable--header-cell.--hover {
        background: $warning;
        color: $text;
    }
    """

    def compose(self) -> ComposeResult:
        yield Select(
            [("15 FPS", 15.0), ("30 FPS", 30.0), ("60 FPS", 60.0), ("Max Speed", 240.0)],
            value=30.0,
            id="training_fps_select",
            allow_blank=False
        )
        with Horizontal(id="save-video-button-container"):
            yield DataTable(id="save-video-button")

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_column(Text("💾 Save Video", justify="center"))

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        if event.control.id == "save-video-button":
            self.post_message(self.SaveVideoRequested())
