# apps/tui/tabs/debug_tab.py

from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll, Grid
from textual.widgets import Checkbox, Static, Select
from typing import Dict, Any

class DebugTab(Vertical):
    """A tab for developer-focused debugging and testing tools."""

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            with Vertical(id="logging_settings_group", classes="settings-group") as vs:
                vs.border_title = "Logging & Notifications"
                with Grid(classes="settings-grid"):
                    popup_options = [("Show All Popups", "all"), ("Show Warnings & Errors", "warnings_errors"), ("Show Only Errors", "errors_only"), ("Show No Popups", "none")]
                    yield Select(popup_options, id="popup_verbosity_select", allow_blank=False, name="Popup Notifications")
                with Vertical(classes="checkbox-container"):
                    yield Checkbox("Enable Event Logging (Logs tab)", id="enable_event_log", value=True)
                    yield Checkbox("Filter TensorFlow startup noise", id="filter_tf_noise_chk", value=True)
                    yield Checkbox("Filter IPC messages from training.log", id="filter_ipc_chk", value=True)

            with Vertical(id="debug_utils_group", classes="settings-group") as vs:
                vs.border_title = "Debugging Utilities"
                with Vertical(classes="checkbox-container"):
                    yield Checkbox("Enable Memory Growth Debugging (objgraph)", id="mem_debug_chk", value=False)

    def get_settings(self) -> Dict[str, Any]:
        """Returns the current state of the debug controls."""
        return {
            "enable_memory_debugging": self.query_one("#mem_debug_chk").value,
            "popup_verbosity": self.query_one("#popup_verbosity_select").value,
            "enable_event_log": self.query_one("#enable_event_log").value,
            "filter_tf_noise": self.query_one("#filter_tf_noise_chk").value,
            "filter_ipc_from_log": self.query_one("#filter_ipc_chk").value,
        }

    def set_debug_settings(self, settings: Dict[str, Any]):
        """Sets the state of the debug controls from a settings dictionary."""
        self.query_one("#mem_debug_chk").value = settings.get("enable_memory_debugging", False)
        self.query_one("#popup_verbosity_select").value = settings.get("popup_verbosity", "all")
        self.query_one("#enable_event_log").value = settings.get("enable_event_log", True)
        self.query_one("#filter_tf_noise_chk").value = settings.get("filter_tf_noise", True)
        self.query_one("#filter_ipc_chk").value = settings.get("filter_ipc_from_log", True)
