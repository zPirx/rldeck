# apps/tui/tabs/fine_tune_lab_tab.py


from typing import Dict, Any, Optional, List
from decimal import Decimal
import sys
import yaml
import tempfile
import os

from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import Button, Static, Input, Label, Select, Tree
from textual.message import Message
from textual.css.query import NoMatches
from textual import on, events

from ..ui.messages import ConfigChanged
from apps.tui.widgets.parameter_tree import ParameterEditorTree
from src.utils.config_utils import coerce_value, adjust_value_with_keys, calculate_step_sizes

class FineTuneLabTab(Vertical):
    class Launch(Message):
        def __init__(self, new_run_name: str, mode: str):
            super().__init__()
            self.new_run_name = new_run_name
            self.mode = mode

    class Cancelled(Message):
        pass

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.current_editing_path: Optional[str] = None
        self._step_sizes: Dict[str, Decimal] = {}

    def compose(self) -> ComposeResult:
        with Vertical(id="finetune_setup_panel"):
            yield Static("Base Run: [b]N/A[/b]", id="finetune_base_run_info")
            yield Label("New Run Name:")
            yield Input(id="finetune_new_run_name_input")
            with Horizontal(id="finetune_quick_params_container"):
                with Vertical(id="finetune_quick_params_panel"):
                    yield Static("Key Parameters", classes="box-title")
                    yield Vertical(id="finetune_quick_params_tree_container")
                with Vertical(id="finetune_editor_panel"):
                    yield Label("Select a Parameter to Edit", id="ft_editor_title")
                    yield Static("", id="ft_editor_param_path")
                    yield Input(id="ft_editor_param_value", classes="-hidden")
                    yield Select([], id="ft_editor_param_select", classes="-hidden", allow_blank=True)
                    yield Static(
                        "[dim]Use ↑/↓ to adjust. Add [b]Shift[/] for large steps or [b]Ctrl[/] for small steps.[/dim]",
                        classes="editor-help-text"
                    )
                    with Vertical(classes="button-bar"):
                        yield Button("Update", id="ft_editor_update_button")
                        yield Button("Reset", id="ft_editor_reset_button", variant="warning")
            with Horizontal(classes="button-bar"):
                yield Button("Resume Run", id="resume_run_btn", variant="primary")
                yield Button("Launch Fine-Tune Run", id="launch_finetune_btn", variant="success")
                yield Button("Undo Last Change", id="ft_undo_btn", variant="warning", disabled=True)
                yield Button("Back to Browser", id="cancel_finetune_btn")

    def activate(self, base_run_id: str):
        self.query_one("#finetune_base_run_info").update(f"Base Run: [b]{base_run_id}[/b]")
        self.refresh_param_tree()
        self.update_launch_buttons()

    def _set_editor_active(self, active: bool, is_changed: bool = False):
        self.query_one("#ft_editor_param_path").display = active
        self.query_one("#ft_editor_update_button").disabled = not active
        self.query_one("#ft_editor_reset_button").disabled = not (active and is_changed)
        self.query_one(".editor-help-text").display = active

        if not active:
            self.query_one("#ft_editor_title").update("Select a Parameter to Edit")
            self.query_one("#ft_editor_param_value").add_class("-hidden")
            self.query_one("#ft_editor_param_select").add_class("-hidden")
        else:
            self.query_one("#ft_editor_title").update("Edit Parameter")

    def _refresh_and_update_all(self):
        """Central function to refresh UI state after a model change."""
        self.refresh_param_tree()
        self.update_launch_buttons()
        self.query_one("#ft_undo_btn").disabled = not self.app.view_model.is_dirty

    def refresh_param_tree(self):
        quick_params_data = self.app.view_model.get_quick_parameters(self.app.ui_settings)
        changed_paths = self.app.view_model.changed_paths
        try:
            tree = self.query_one("#finetune_quick_params_tree", ParameterEditorTree)
            tree.rebuild_tree(quick_params_data, changed_paths)
        except NoMatches:
            tree_container = self.query_one("#finetune_quick_params_tree_container")
            new_tree = ParameterEditorTree(quick_params_data, changed_paths, id="finetune_quick_params_tree")
            tree_container.mount(new_tree)

        self._set_editor_active(False)

    def update_launch_buttons(self):
        mode = self.app.view_model.check_continuation_mode()
        is_resume = mode == "resume"

        self.query_one("#resume_run_btn").disabled = not is_resume
        self.query_one("#launch_finetune_btn").disabled = is_resume

        user_id = self.app.ui_settings.get("user_id", "user1")
        base_id_full = self.app.view_model.base_preset_name.replace("continuation_of_", "") if self.app.view_model.base_preset_name else "run"
        algo = self.app.view_model.get_parameter("agent.algorithm") or "agent"
        base_id_short = base_id_full.split('_')[-1]

        suggested_name = f"{mode}_{algo}_{base_id_short}_{user_id}"
        self.query_one("#finetune_new_run_name_input").value = suggested_name

    def _update_quick_param(self):
        path = self.current_editing_path
        if not path: return

        input_widget = self.query_one("#ft_editor_param_value", Input)
        select_widget = self.query_one("#ft_editor_param_select", Select)
        new_value_untyped = str(select_widget.value) if not select_widget.has_class("-hidden") else input_widget.value

        original_value = self.app.view_model.get_parameter(path)
        final_value = coerce_value(new_value_untyped, original_value)

        success = self.app.view_model.update_parameter(path, final_value)
        if not success:
            self.app.notify(self.app.view_model.last_error, severity="error", timeout=8)
            return

        self.app.post_message(ConfigChanged(is_full_refresh=False, source="user"))
        self._refresh_and_update_all()
        self._set_editor_active(False)

    def _reset_selected_parameter(self):
        path = self.current_editing_path
        if not path: return
        success = self.app.view_model.reset_parameter_to_original(path)
        if success:
            self.app.notify(f"Reset '{path}' to its original value.")
            self.app.post_message(ConfigChanged(is_full_refresh=False, source="user_reset"))
            self._refresh_and_update_all()
            self._set_editor_active(False)
        else:
            self.app.notify(f"Failed to reset: {self.app.view_model.last_error}", severity="error")

    def _undo_last_change(self):
        undone_path = self.app.view_model.undo_last_change()
        if undone_path:
            self.app.notify(f"Reverted change for '{undone_path}'")
            self.app.post_message(ConfigChanged(is_full_refresh=False, source="user_undo"))
            self._refresh_and_update_all()
            self._set_editor_active(False)
        else:
            self.app.notify("No changes to undo.", severity="warning")

    async def on_key(self, event: events.Key) -> None:
        if not self.query_one("#ft_editor_update_button").disabled:
            focused_widget = self.app.focused
            if focused_widget and focused_widget.id in ["ft_editor_param_value", "ft_editor_param_select"]:
                if "up" in event.name or "down" in event.name:
                    widget = focused_widget
                    current_value_str = str(widget.value)
                    new_value_str = adjust_value_with_keys(current_value_str, event.name, self._step_sizes)
                    if new_value_str is not None and new_value_str != current_value_str:
                        widget.value = new_value_str
                        if isinstance(widget, Input):
                            widget.action_end()
                        event.prevent_default()
                        event.stop()

    @on(Tree.NodeSelected)
    def on_tree_node_selected(self, event: Tree.NodeSelected):
        if event.control.id != "finetune_quick_params_tree": return

        node, node_data = event.node, event.node.data
        if node_data.get("is_branch") or not node_data.get("path"):
            self._set_editor_active(False); return

        path = node_data["path"]
        is_changed = path in self.app.view_model.changed_paths
        self._set_editor_active(True, is_changed=is_changed)
        self.current_editing_path = path
        original_value = node_data.get("value")
        self._step_sizes = calculate_step_sizes(str(original_value))

        self.query_one("#ft_editor_param_path").update(f"[b]Editing:[/b] {self.current_editing_path}")

        input_widget = self.query_one("#ft_editor_param_value", Input)
        select_widget = self.query_one("#ft_editor_param_select", Select)
        options: Optional[List[str]] = None
        select_value = str(original_value)

        if self.current_editing_path == "game_setup.grid_size": options = self.app.view_model.get_available_grid_sizes()
        elif isinstance(original_value, bool): options = ["True", "False"]

        if options:
            input_widget.add_class("-hidden"); select_widget.remove_class("-hidden")
            select_widget.set_options([(opt, opt) for opt in options]); select_widget.value = select_value
            select_widget.focus()
        else:
            select_widget.add_class("-hidden"); input_widget.remove_class("-hidden")
            input_widget.value = str(original_value); input_widget.focus()

    @on(Input.Submitted)
    def on_input_submitted(self, event: Input.Submitted):
        if event.input.id == "ft_editor_param_value":
            self._update_quick_param()

    @on(Button.Pressed)
    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id in ["launch_finetune_btn", "resume_run_btn"]:
            new_name = self.query_one("#finetune_new_run_name_input").value.strip()
            mode = "finetune" if event.button.id == "launch_finetune_btn" else "resume"
            if not new_name:
                self.app.notify("New run name cannot be empty.", severity="error")
                return
            self.post_message(self.Launch(new_run_name=new_name, mode=mode))
        elif event.button.id == "cancel_finetune_btn":
            self.post_message(self.Cancelled())
        elif event.button.id == "ft_editor_update_button":
            self._update_quick_param()
        elif event.button.id == "ft_editor_reset_button":
            self._reset_selected_parameter()
        elif event.button.id == "ft_undo_btn":
            self._undo_last_change()
