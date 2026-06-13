# apps/tui/tabs/training_log_tab.py

from textual.app import ComposeResult
from textual.containers import Container, Horizontal
from textual.widgets import RichLog, Button
from textual.message import Message
from rich.text import Text

class TrainingLogTab(Container):
    """A widget to display the raw, unfiltered log output from a training process."""

    class CopyLog(Message):
        """A message sent when the copy button is pressed."""
        pass

    def compose(self) -> ComposeResult:
        """Compose the layout of the training log viewer."""
        yield RichLog(id="full_training_log", highlight=True, markup=True, auto_scroll=True, classes="log-viewer")
        with Horizontal(classes="log-controls"):
            yield Button("Copy to Clipboard", id="copy-log-btn")

    def on_mount(self) -> None:
        """Clear the log when the widget is first mounted."""
        self.clear_log()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handles the copy-to-clipboard button press by posting a message."""
        if event.button.id == "copy-log-btn":
            self.post_message(self.CopyLog())

    def add_log_line(self, line: str) -> None:
        log_widget = self.query_one(RichLog)

        # Check if line is already Rich markup
        if "[" in line and "]" in line:
            log_widget.write(line) # Textual handles markup automatically in RichLog
        else:
            # Fallback styling
            if "error" in line.lower() or "fail" in line.lower():
                log_widget.write(f"[bold red]{line}[/]")
            elif "ep" in line.lower() and "|" in line:
                log_widget.write(f"[cyan]{line}[/]") # Progress lines
            else:
                log_widget.write(line)

    def clear_log(self) -> None:
        """Clears all content from the log widget."""
        self.query_one(RichLog).clear()
