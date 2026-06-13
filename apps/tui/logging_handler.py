# apps/tui/logging_handler.py
import logging
from textual.app import App
from .ui.messages import LogMessage

class TuiLogHandler(logging.Handler):
    """
    A custom logging handler that sends log records to the TUI app as messages.
    """
    def __init__(self, app: App):
        super().__init__()
        self.app = app

    def emit(self, record: logging.LogRecord):
        """
        Formats the log record and posts it as a LogMessage to the app.
        """
        try:
            message = self.format(record)
            self.app.post_message(LogMessage(message))
        except Exception:
            self.handleError(record)
