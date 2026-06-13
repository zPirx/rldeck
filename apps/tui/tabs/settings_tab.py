# apps/tui/tabs/settings_tab.py

from textual.widgets import Button, TabbedContent, TabPane, Input
from textual.containers import Vertical, Grid
from textual.message import Message
from textual import on
from typing import Dict, Any, List

from .general_tab import GeneralSettingsTab
from .output_tab import OutputSettingsTab
from .debug_tab import DebugTab
from .test_tab import TestTab
from .arena_settings_tab import ArenaSettingsTab
from ..ui.view_models import ConfigViewModel

class SettingsTab(Vertical):
    """A container for all settings-related sub-tabs."""

    class SaveSettingsPressed(Message): pass

    def __init__(self, view_model: ConfigViewModel, settings: Dict[str, Any], tab_ids: List[str], **kwargs):
        super().__init__(**kwargs)
        self.view_model = view_model
        self.settings = settings
        self.tab_ids = tab_ids

    def compose(self):
        with TabbedContent(id="settings_sub_tabs"):
            with TabPane("General", id="general_settings_pane"):
                yield GeneralSettingsTab(self.settings, self.tab_ids)
            with TabPane("Output", id="output_settings_pane"):
                yield OutputSettingsTab(view_model=self.view_model)
            with TabPane("Arena", id="arena_settings_pane"):
                yield ArenaSettingsTab()
            with TabPane("LLM", id="llm_settings_pane"):
                with Vertical(id="llm_connectivity_group", classes="settings-group") as vs:
                    vs.border_title = "LLM Connectivity"
                    with Grid(classes="settings-grid"):
                        yield Input(
                            placeholder="http://127.0.0.1:8080",
                            id="llm_endpoint_input",
                            name="LLM Endpoint URL"
                        )
            with TabPane("Debug", id="debug_settings_pane"):
                yield DebugTab()
            with TabPane("Test", id="test_settings_pane"):
                yield TestTab()
        yield Button("Save All Settings", id="save_settings_button", variant="primary")

    def on_mount(self) -> None:
        self.query_one(GeneralSettingsTab).set_settings(self.settings)
        self.query_one(OutputSettingsTab).set_settings(self.settings)
        self.query_one(ArenaSettingsTab).set_settings(self.settings)
        self.query_one(DebugTab).set_debug_settings(self.settings)
        self.query_one("#llm_endpoint_input").value = self.settings.get("llm_endpoint", "http://127.0.0.1:8080")

    def on_config_changed(self):
        """
        A method called by the main app when the configuration changes.
        OutputSettingsTab no longer needs dynamic updates, so this is now empty
        but kept for potential future use.
        """
        pass

    @on(Button.Pressed, "#save_settings_button")
    def on_save_button_pressed(self, event: Button.Pressed) -> None:
        self.post_message(self.SaveSettingsPressed())

    def get_settings(self) -> Dict[str, Any]:
        """Gathers settings from all child tabs and merges them."""
        settings = {}
        settings.update(self.query_one(GeneralSettingsTab).get_settings())
        settings.update(self.query_one(OutputSettingsTab).get_settings())
        settings.update(self.query_one(ArenaSettingsTab).get_settings())
        settings.update(self.query_one(DebugTab).get_settings())
        settings["llm_endpoint"] = self.query_one("#llm_endpoint_input").value
        return settings
