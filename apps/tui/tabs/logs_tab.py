# apps/tui/tabs/logs_tab.py

import os
from datetime import datetime
from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import TabbedContent, TabPane, RichLog, Button
from textual.css.query import NoMatches
from textual.binding import Binding

from .training_log_tab import TrainingLogTab

class LogsTab(Vertical):
    """A container tab that holds separate panes for different application logs."""

    BINDINGS = [
        Binding("ctrl+k", "copy_active_log", "Copy Log"),
        Binding("ctrl+w", "save_active_log", "Write Log to File"),
    ]

    def compose(self) -> ComposeResult:
        """Compose the layout with nested tabs for each log."""
        with TabbedContent(id="log_tabs"):
            with TabPane("Training Log", id="training_log_pane"):
                yield TrainingLogTab()
            with TabPane("Event Log", id="event_log_pane"):
                # --- Use the consistent class names ---
                with Vertical(classes="log-container"):
                    yield RichLog(id="event_log", highlight=True, markup=True, auto_scroll=True, classes="log-viewer")
                    with Horizontal(classes="log-controls"):
                        yield Button("Copy to Clipboard", id="copy_event_log_btn")

    def on_mount(self) -> None:
        """Initialize the event log with a message."""
        self.query_one("#event_log", RichLog).write("[dim]Application UI events will be logged here...[/dim]")

    def add_event_log_line(self, message: str) -> None:
        """Adds a new line to the event log."""
        try:
            self.query_one("#event_log", RichLog).write(message)
        except NoMatches:
            pass

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle the button press for the event log's copy button."""
        if event.button.id == "copy_event_log_btn":
            self.query_one(TabbedContent).active = "event_log_pane"
            self.action_copy_active_log()

    def on_training_log_tab_copy_log(self, message: TrainingLogTab.CopyLog) -> None:
        """Handles the request from the child TrainingLogTab to copy its content."""
        self.action_copy_active_log()

    def _get_active_log_content(self) -> tuple[str, str, RichLog | None]:
        """Helper to get the content and name of the currently visible log."""
        log_tabs = self.query_one(TabbedContent)
        active_pane_id = log_tabs.active
        if active_pane_id == "training_log_pane":
            log_widget = self.query_one(TrainingLogTab).query_one(RichLog)
            log_name = "training_log"
        elif active_pane_id == "event_log_pane":
            log_widget = self.query_one("#event_log", RichLog)
            log_name = "event_log"
        else:
            return "unknown", "", None
        log_lines = ["".join(segment.text for segment in strip._segments) for strip in log_widget.lines]
        return log_name, "\n".join(log_lines), log_widget

    def action_copy_active_log(self) -> None:
        """Copies the content of the currently active log to the clipboard."""
        log_name, log_text, _ = self._get_active_log_content()
        if not log_text:
            self.app.notify("Log is empty, nothing to copy.", severity="warning")
            return
        self.app.copy_to_clipboard(log_text)
        self.app.notify(f"{log_name.replace('_', ' ').title()} copied to clipboard.")

    def action_save_active_log(self) -> None:
        """Saves the content of the currently active log to a timestamped file."""
        log_name, log_text, _ = self._get_active_log_content()
        if not log_text:
            self.app.notify("Log is empty, nothing to save.", severity="warning")
            return
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{log_name}_{timestamp}.txt"
        if log_name == "training_log":
            save_dir = "data/user_config/logs"
            if self.app.current_run_output_dir:
                save_dir = os.path.join(self.app.current_run_output_dir, "logs")
            else:
                 self.app.notify("Cannot save Training Log: No run is active.", severity="error")
                 return
        else:
            save_dir = "data/user_config/logs"
        os.makedirs(save_dir, exist_ok=True)
        save_path = os.path.join(save_dir, filename)
        try:
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(log_text)
            self.app.notify(f"Log saved to:\n{save_path}", title="File Saved")
        except IOError as e:
            self.app.notify(f"Error saving log file: {e}", severity="error")
