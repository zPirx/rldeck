# apps/tui/tabs/general_tab.py
from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll, Grid
from textual.widgets import Input, Checkbox, Select
from typing import Dict, Any, List

from src.engine.rulesets.snake.styles import STYLES
from src.engine.rulesets.snake.effects import EFFECT_REGISTRY

class GeneralSettingsTab(Vertical):
    """A tab for general application and UI behavior settings."""

    def __init__(self, settings: Dict[str, Any], tab_ids: List[str], **kwargs):
        super().__init__(**kwargs)
        self.settings = settings
        self.tab_ids = tab_ids

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            with Vertical(id="general_settings_group", classes="settings-group") as vs:
                vs.border_title = "General UI & Behavior"
                with Grid(classes="settings-grid"):
                    yield Input(placeholder="e.g., user1", id="user_id_input", name="User ID")
                    startup_tab_options = [(tab_id.replace("_", " ").title(), tab_id) for tab_id in self.tab_ids]
                    yield Select(startup_tab_options, id="startup_tab_select", allow_blank=False, name="Startup Tab")
                with Vertical(classes="checkbox-container"):
                    yield Checkbox("Switch to Live Session on run start", id="auto_switch_on_run", value=True)
                    yield Checkbox("Auto-expand Live Config on change", id="auto_expand_live_config", value=True)

            with Vertical(id="appearance_settings_group", classes="settings-group") as vs:
                vs.border_title = "Appearance"
                with Grid(classes="settings-grid"):
                    style_options = [(style["name"], key) for key, style in STYLES.items()]
                    yield Select(style_options, id="snake_style_select", allow_blank=False, name="Snake Style")

            with Vertical(id="visual_effects_group", classes="settings-group") as vs:
                vs.border_title = "Visual Effects"
                with Grid(classes="settings-grid"):
                    pulse_options = [(name.replace("_", " ").title(), name) for name in EFFECT_REGISTRY["body"].keys()]
                    particle_options = [(name.replace("_", " ").title(), name) for name in EFFECT_REGISTRY["spawn"].keys()]
                    yield Select(pulse_options, id="pulse_effect_select", allow_blank=False, name="Pulse Effect")
                    yield Select(particle_options, id="particle_effect_select", allow_blank=False, name="Particle Effect")

    def set_settings(self, settings: Dict[str, Any]):
        """Sets the state of the controls from a settings dictionary."""
        self.query_one("#user_id_input").value = settings.get("user_id", "user1")
        self.query_one("#auto_switch_on_run").value = settings.get("auto_switch_to_live_session", True)
        self.query_one("#auto_expand_live_config").value = settings.get("auto_expand_live_config", True)

        style_select = self.query_one("#snake_style_select")
        saved_style = settings.get("snake_style", "classic")
        style_select.value = saved_style if saved_style in STYLES else "classic"

        pulse_select = self.query_one("#pulse_effect_select")
        saved_pulse = settings.get("pulse_effect", "complementary")
        pulse_select.value = saved_pulse if saved_pulse in EFFECT_REGISTRY["body"] else "none"

        particle_select = self.query_one("#particle_effect_select")
        saved_particle = settings.get("particle_effect", "simple_particles")
        particle_select.value = saved_particle if saved_particle in EFFECT_REGISTRY["spawn"] else "none"

        startup_tab_select = self.query_one("#startup_tab_select")
        saved_startup_tab = settings.get("startup_tab_id", "run_setup_tab")
        startup_tab_select.value = saved_startup_tab if saved_startup_tab in self.tab_ids else "run_setup_tab"

    def get_settings(self) -> Dict[str, Any]:
        """Gathers the current state of the controls into a dictionary."""
        startup_tab_select = self.query_one("#startup_tab_select")
        startup_tab_value = startup_tab_select.value if startup_tab_select.value is not Select.BLANK else "run_setup_tab"
        style_select = self.query_one("#snake_style_select")
        style_value = style_select.value if style_select.value is not Select.BLANK else "classic"
        pulse_select = self.query_one("#pulse_effect_select")
        pulse_value = pulse_select.value if pulse_select.value is not Select.BLANK else "none"
        particle_select = self.query_one("#particle_effect_select")
        particle_value = particle_select.value if particle_select.value is not Select.BLANK else "none"

        return {
            "user_id": self.query_one("#user_id_input").value,
            "auto_switch_to_live_session": self.query_one("#auto_switch_on_run").value,
            "auto_expand_live_config": self.query_one("#auto_expand_live_config").value,
            "startup_tab_id": startup_tab_value,
            "snake_style": style_value,
            "pulse_effect": pulse_value,
            "particle_effect": particle_value,
        }
