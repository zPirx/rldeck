# apps/tui/tabs/rules_tab.py

from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import Button, Static, DataTable

from apps.tui.ui.view_models import ConfigViewModel
from apps.tui.widgets.modal_dialogs import AddRuleDialog

class RulesTab(Vertical):
    """
    A widget for viewing and managing small, additive game rules.
    This now clearly distinguishes them from the main game 'Ruleset'.
    """

    def __init__(self, view_model: ConfigViewModel, **kwargs) -> None:
        super().__init__(**kwargs)
        self.view_model = view_model

    def compose(self) -> ComposeResult:
        yield Static("Manage Additive Game Rules", classes="sub-title")
        yield Static("[dim]These are small modifiers applied on top of the main game mode (Ruleset).[/dim]", classes="sub-title")
        yield DataTable(id="rules_table", zebra_stripes=True)
        with Horizontal(classes="button-bar"):
            yield Button("Add Rule", id="add_rule_button", variant="success")
            yield Button("Remove Selected Rule", id="remove_rule_button", variant="error")

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_column("Rule Name", key="name")
        table.add_column("Parameters", key="params")
        self._update_table()

    def _update_table(self):
        table = self.query_one(DataTable)
        table.clear()
        # This path is still valid in our new RunConfig
        rules = self.view_model.get_parameter("game_rules") or []
        for i, rule in enumerate(rules):
            param_str = ", ".join(f"{k}={v}" for k, v in rule.get("params", {}).items())
            table.add_row(rule.get("name", "N/A"), param_str, key=str(i))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "add_rule_button":
            self.app.push_screen(AddRuleDialog(self.view_model), self._on_rule_added)
        elif event.button.id == "remove_rule_button":
            table = self.query_one(DataTable)
            if table.cursor_row >= 0:
                # The ViewModel handles the list modification safely
                rules = self.view_model.get_parameter("game_rules") or []
                if 0 <= table.cursor_row < len(rules):
                    rules.pop(table.cursor_row)
                    self.view_model.update_parameter("game_rules", rules)
                    self.app.post_message(ConfigChanged(is_full_refresh=False))

    def _on_rule_added(self, did_add: bool):
        if did_add:
            # A full ConfigChanged message will trigger our refresh
            pass

    def refresh_from_view_model(self):
        """Public method to explicitly refresh the content from the view model."""
        self._update_table()
