# apps/tui/tabs/run_setup_tab.py

import sys
import yaml
import tempfile
import json
import re
from typing import List, Optional, Dict, Any, Generator
from datetime import datetime
from decimal import Decimal

from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import Button, Static, Select, Input, Label, DataTable, Tree
from textual.widgets.tree import TreeNode
from textual import events
from textual.message import Message
from textual.binding import Binding
from textual.css.query import NoMatches
from textual import on
from textual.worker import Worker, WorkerState
from rich.text import Text

from apps.tui.ui.view_models import ConfigViewModel
from ..ui.messages import LaunchTraining, PresetsModified, RemoveFromQuickParams, ConfigChanged
from apps.tui.widgets.modal_dialogs import SavePresetDialog, ConfirmationDialog, EditPresetDialog, ImportPresetDialog
from ..widgets.parameter_tree import ParameterEditorTree
from src.utils.config_utils import coerce_value, adjust_value_with_keys, calculate_step_sizes

class RunSetupTab(Vertical):
    BINDINGS = [Binding("ctrl+s", "save_preset", "Save Preset", show=True)]

    def __init__(self, view_model: ConfigViewModel, **kwargs) -> None:
        super().__init__(**kwargs)
        self.view_model = view_model
        self.selected_preset_key: Optional[str] = None
        self.current_editing_path: Optional[str] = None
        self._step_sizes: Dict[str, Decimal] = {}
        self.sort_by = "created_at"
        self.sort_order = "DESC"

    def compose(self) -> ComposeResult:
        with Vertical(id="run_setup_container"):
            with Vertical(id="preset_hub_container"):
                yield Input(placeholder="Search presets by name, tag, or description...", id="preset_search_input")
                yield DataTable(id="preset_browser_table", zebra_stripes=True, cursor_type="row")
                with Horizontal(classes="button-bar"):
                    yield Button("Load", id="load_preset_btn", variant="success")
                    yield Button("Save Preset", id="save_preset_btn")
                    yield Button("Save As...", id="save_as_preset_btn")
                    yield Button("Import...", id="import_preset_btn")
                    yield Button("Edit", id="edit_preset_btn")
                    yield Button("Delete", id="delete_preset_btn", variant="error")
            with Horizontal(id="quick_params_container"):
                with Vertical(id="quick_params_panel"):
                    yield Static("Quick Parameters", classes="box-title")
                    yield Vertical(id="quick_params_tree_container")
                with Vertical(id="quick_params_editor_panel"):
                    yield Label("Select a Parameter to Edit", id="qpe_title")
                    yield Static("", id="qpe_param_path")
                    yield Input(id="qpe_param_value", classes="-hidden")
                    yield Select([], id="qpe_param_select", classes="-hidden", allow_blank=True)
                    yield Static(
                        "[dim]Use ↑/↓ to adjust. Add [b]Shift[/] for large steps or [b]Ctrl[/] for small steps.[/dim]",
                        classes="editor-help-text"
                    )
                    with Vertical(classes="button-bar"):
                        yield Button("Update", id="qpe_update_button")
                        yield Button("Revert Draft", id="qpe_reset_button", variant="warning")
                        yield Button("Remove", id="qpe_remove_button", variant="error")
            with Horizontal(id="launch_bar", classes="button-bar"):
                yield Button("Launch New Training Run", id="launch_train_btn", variant="primary")
                yield Button("Revert All Draft Changes", id="undo_change_btn", variant="warning", disabled=True)

    def on_key(self, event: events.Key) -> None:
        """Handle key events for value adjustment in the editor."""
        if not self.query_one("#qpe_update_button").disabled:
            focused_widget = self.app.focused
            if focused_widget and focused_widget.id in ["qpe_param_value", "qpe_param_select"]:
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

    def _set_editor_active(self, active: bool, is_changed: bool = False):
        self.query_one("#qpe_param_path").display = active
        self.query_one("#qpe_update_button").disabled = not active
        self.query_one("#qpe_remove_button").disabled = not active
        self.query_one("#qpe_reset_button").disabled = not (active and is_changed)
        self.query_one(".editor-help-text").display = active
        self.query_one("#undo_change_btn").disabled = not self.view_model.is_dirty

        if not active:
            self.query_one("#qpe_title").update("Select a Parameter to Edit")
            self.query_one("#qpe_param_value").add_class("-hidden")
            self.query_one("#qpe_param_select").add_class("-hidden")
        else:
            self.query_one("#qpe_title").update("Edit Parameter")

    def trigger_deep_rescan(self):
        self.app.run_worker(
            self.view_model.metadata_manager.rescan_presets,
            thread=True,
            name="rescan_presets_worker",
            group="ui_refresh"
        )

    def refresh_ui_from_view_model(self):
        search_input = self.query_one("#preset_search_input", Input)
        self._refresh_preset_table(search_input.value or "%")
        self.refresh_config_trees()
        if hasattr(self.app, 'ui_update_complete_event'):
            self.app.ui_update_complete_event.set()

    def refresh_config_trees(self):
        """Forces a rebuild of the Quick Parameters tree from current settings."""
        # Force reload the settings from the service's source of truth
        current_settings = self.app.workspace_service.ui_settings
        quick_params_data = self.view_model.get_quick_parameters(current_settings)
        changed_paths = self.view_model.changed_paths

        try:
            # Rebuild the existing tree
            tree = self.query_one("#quick_params_tree", ParameterEditorTree)
            tree.rebuild_tree(quick_params_data, changed_paths)
        except NoMatches:
            # If the container exists but tree doesn't, mount it
            tree_container = self.query_one("#quick_params_tree_container")
            tree_container.query("*").remove() # Clear existing
            new_tree = ParameterEditorTree(quick_params_data, changed_paths, id="quick_params_tree")
            tree_container.mount(new_tree)

        self._set_editor_active(False)
        self._update_editability()

    def on_mount(self) -> None:
        table = self.query_one("#preset_browser_table", DataTable)
        table.add_column(Text("Preset"), key="name", width=40)
        table.add_column(Text("Tags"), key="tags")
        table.add_column(Text("Created At"), key="created_at", width=20)
        search_input = self.query_one("#preset_search_input", Input)
        last_search = self.app.ui_settings.get("last_preset_search", "")
        search_input.value = last_search

    def _on_presets_loaded(self, presets: List[Dict[str, Any]]):
        table = self.query_one("#preset_browser_table")
        table.loading = False
        table.clear()

        for column in table.columns.values():
            label_text = column.label.plain if isinstance(column.label, Text) else str(column.label)
            label_text = label_text.replace(" ↓", "").replace(" ↑", "")
            if column.key == self.sort_by:
                label_text += " ↓" if self.sort_order == "DESC" else " ↑"
            column.label = Text(label_text)

        is_temporary_config_loaded = self.view_model.base_preset_name != self.view_model.selected_preset
        base_preset = self.view_model.base_preset_name
        selected_preset = self.view_model.selected_preset
        cursor_row_to_set = 0

        if is_temporary_config_loaded and base_preset:
            display_name = f"👻 [default](MODIFIED) {base_preset}[/]"
            tags_str = ", ".join(self.view_model.get_current_tags())
            style = "on #D86018"
            table.add_row(Text.from_markup(display_name, style=style), Text(tags_str, style=style), Text("Now", style=f"dim {style}"), key=base_preset)

        for preset in presets:
            preset_name = preset['name']
            if is_temporary_config_loaded and preset_name == base_preset:
                continue

            tags_json = preset.get('tags'); tags_list = json.loads(tags_json or '[]')
            tags_str = ", ".join(tags_list)
            is_default = preset.get('is_default'); icon = "📖" if is_default else "💾"
            variant = "primary" if is_default else "default"
            display_name_markup = f"{icon} [{variant}]{preset_name}[/]"
            created_at_str = preset.get("created_at", "N/A"); date_str = "N/A"
            if created_at_str != "N/A":
                try:
                    date_obj = datetime.strptime(created_at_str, "%Y-%m-%d %H:%M:%S")
                    date_str = date_obj.strftime("%Y-%m-%d %H:%M:%S")
                except ValueError: date_str = created_at_str

            row_style = ""
            if not is_temporary_config_loaded and preset_name == selected_preset:
                row_style = "on #4A3C0A"
                cursor_row_to_set = table.row_count
            table.add_row(Text.from_markup(display_name_markup, style=row_style), Text(tags_str, style=row_style), Text(date_str, style=row_style), key=preset_name)

        if table.row_count > 0:
            table.move_cursor(row=cursor_row_to_set, animate=False)
            self.selected_preset_key = list(table.rows.keys())[table.cursor_row].value if table.cursor_row < len(table.rows) else None
        else: self.selected_preset_key = None

        self._update_action_buttons()

    def _refresh_preset_table(self, query: str = "%"):
        table = self.query_one("#preset_browser_table")
        table.loading = True
        table.clear()

        self.run_worker(
            lambda: self.view_model.metadata_manager.find_presets(
                query=query,
                game=self.app.game_name,
                sort_by=self.sort_by,
                sort_order=self.sort_order
            ),
            name="find_presets_worker",
            thread=True,
            exclusive=True,
            group="db_query"
        )

    def _update_action_buttons(self):
        is_temp_preset = self.selected_preset_key is not None and self.selected_preset_key.startswith(("loaded_from_", "continuation_of_"))
        selected_is_default = self.view_model.is_preset_default(self.selected_preset_key or "")
        is_config_dirty = self.view_model.is_dirty
        can_overwrite_base = not self.view_model.is_preset_default(self.view_model.base_preset_name or "")

        self.query_one("#load_preset_btn").disabled = self.selected_preset_key is None or is_temp_preset
        self.query_one("#edit_preset_btn").disabled = selected_is_default or is_temp_preset or self.selected_preset_key is None
        self.query_one("#delete_preset_btn").disabled = selected_is_default or is_temp_preset or self.selected_preset_key is None
        self.query_one("#save_as_preset_btn").disabled = self.view_model.run_config is None
        self.query_one("#save_preset_btn").disabled = not (is_config_dirty and can_overwrite_base)
        self.query_one("#undo_change_btn").disabled = not self.view_model.is_dirty

    def _update_editability(self):
        is_default = self.view_model.is_preset_default(self.view_model.selected_preset or "")
        try:
            self.query_one("#quick_params_tree").disabled = is_default
        except NoMatches:
            pass

    def _update_quick_param(self):
        path = self.current_editing_path
        if not path: return
        input_widget = self.query_one("#qpe_param_value", Input)
        select_widget = self.query_one("#qpe_param_select", Select)

        active_widget = select_widget if not select_widget.has_class("-hidden") else input_widget
        value_str = str(active_widget.value)

        original_value = self.view_model.get_parameter(path)
        final_value = coerce_value(value_str, original_value)

        success = self.view_model.update_parameter(path, final_value)

        if not success:
            self.app.notify(self.view_model.last_error, severity="error", timeout=8); return

        self._set_editor_active(False)
        self.query_one("#quick_params_tree").focus()

    def _launch_training(self):
        if self.view_model.run_config is None:
            self.app.notify(f"Config invalid: {self.view_model.last_error}", severity="error")
            return

        # CRITICAL FIX: Ensure this is treated as a NEW run by clearing
        # internal resolved paths before building.
        self.view_model.run_config.internal_resolved_output_dir = None

        final_config = self.app.get_run_config_with_ui_overrides()
        try:
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False, encoding='utf-8') as tmp:
                yaml.dump(final_config, tmp, sort_keys=False)
                temp_config_path = tmp.name
        except Exception as e:
            self.app.notify(f"Could not create temp config: {e}", severity="error")
            return

        command = [sys.executable, "-m", "apps.cli.main", "train", "--config", temp_config_path]
        is_marl = self.view_model.run_config.agent.type == "multi"

        # Pull the IPC port from the config or use default
        ipc_port = final_config.get("training", {}).get("ipc_port")

        self.post_message(LaunchTraining(
            command=command,
            temp_config_path=temp_config_path,
            is_marl=is_marl,
            ipc_port=ipc_port,
            run_output_dir=None # Let the builder generate a fresh one
        ))

    def _remove_quick_param(self):
        """Action triggered by the 'Remove' button in the Quick Params Editor."""
        path_to_remove = self.current_editing_path
        if not path_to_remove:
            return

        # Post the message to the APP so it can update WorkspaceService
        self.post_message(RemoveFromQuickParams(path_to_remove))

        # UI Cleanup
        self._set_editor_active(False)
        self.current_editing_path = None

    def _load_selected_preset(self):
        if self.selected_preset_key and self.view_model.load_preset(self.selected_preset_key):
            pass
        elif self.selected_preset_key:
            self.app.notify(f"Failed to load: {self.view_model.last_error}", severity="error", timeout=10.0)

    def _undo_last_change(self):
        reverted_path_list = self.view_model.undo_last_change()
        if reverted_path_list:
            self.app.notify(f"Reverted all {len(reverted_path_list)} draft changes.")
            self.current_editing_path = None
        else:
            self.app.notify("No draft changes to revert.", severity="warning")

    def _reset_selected_parameter(self):
        path_to_reset = self.current_editing_path
        if not path_to_reset: return

        success = self.view_model.reset_parameter_to_original(path_to_reset)
        if success:
            self.app.notify(f"Reverted draft change for '{path_to_reset}'.")
        else:
            self.app.notify(f"Failed to revert draft: {self.view_model.last_error}", severity="error")

    def action_save_preset(self) -> None:
        if self.query_one("#save_preset_btn").disabled:
            self.app.notify("Save is not available for default presets or unmodified configurations.", severity="warning"); return
        base_name = self.view_model.base_preset_name
        if not base_name:
            self.app.notify("Cannot save: No base preset to overwrite.", severity="error"); return
        success, error = self.view_model.overwrite_preset(base_name)
        if success:
            self.app.notify(f"Preset '{base_name}' saved successfully."); self.post_message(PresetsModified())
        else:
            self.app.notify(f"Error: {error}", severity="error")

    @on(Worker.StateChanged)
    def on_worker_state_changed(self, event: Worker.StateChanged) -> None:
        if event.worker.name == "rescan_presets_worker" and event.state == WorkerState.SUCCESS:
            self.refresh_ui_from_view_model()
        elif event.worker.name == "find_presets_worker" and event.state == WorkerState.SUCCESS:
            self._on_presets_loaded(event.worker.result)

    @on(DataTable.HeaderSelected)
    def on_data_table_header_selected(self, event: DataTable.HeaderSelected):
        column_key = event.column_key.value
        if self.sort_by == column_key: self.sort_order = "ASC" if self.sort_order == "DESC" else "DESC"
        else: self.sort_by = column_key; self.sort_order = "DESC"
        self._refresh_preset_table(self.query_one("#preset_search_input").value); event.stop()

    @on(DataTable.RowSelected)
    def on_data_table_row_selected(self, event: DataTable.RowSelected):
        self.selected_preset_key = event.row_key.value if event.row_key else None
        self._update_action_buttons()
        event.stop()

    @on(Input.Changed)
    def on_input_changed(self, event: Input.Changed):
        if event.input.id == "preset_search_input":
            self.app.ui_settings['last_preset_search'] = event.value
            self.trigger_deep_rescan()

    @on(Input.Submitted)
    def on_input_submitted(self, event: Input.Submitted):
        if event.input.id == "qpe_param_value": self._update_quick_param()

    @on(PresetsModified)
    def on_presets_modified(self, event: "PresetsModified") -> None:
        self.trigger_deep_rescan()

    @on(Tree.NodeSelected)
    def on_tree_node_selected(self, event: Tree.NodeSelected):
        if event.control.id != "quick_params_tree": return
        node, node_data = event.node, event.node.data
        if event.control.disabled or node_data.get("is_branch") or not node_data.get("path"):
            self._set_editor_active(False); return

        path = node_data["path"]
        is_changed = path in self.view_model.changed_paths
        self._set_editor_active(True, is_changed=is_changed)

        self.current_editing_path = path; current_value = node_data.get("value")

        original_value_in_base = self.view_model._get_nested_dict(self.view_model._last_saved_config_dict, path)
        self._step_sizes = calculate_step_sizes(str(original_value_in_base))

        self.query_one("#qpe_param_path").update(f"[b]Editing:[/b] {self.current_editing_path}")
        input_widget = self.query_one("#qpe_param_value", Input)
        select_widget = self.query_one("#qpe_param_select", Select)
        options: Optional[List[str]] = None
        select_value = str(current_value)
        if self.current_editing_path == "game_setup.grid_size": options = self.view_model.get_available_grid_sizes()
        elif self.current_editing_path == "agent.algorithm": options = self.view_model.get_available_algorithms()
        elif self.current_editing_path.endswith("ruleset_id"): options = self.view_model.get_available_rulesets()
        elif self.current_editing_path.endswith("device"): options = ["auto", "cpu", "gpu"]
        elif isinstance(current_value, bool): options = ["True", "False"]
        if options:
            input_widget.add_class("-hidden"); select_widget.remove_class("-hidden")
            select_widget.set_options([(opt, opt) for opt in options]); select_widget.value = select_value
            select_widget.focus()
        else:
            select_widget.add_class("-hidden"); input_widget.remove_class("-hidden")
            input_widget.value = str(current_value); input_widget.focus()
        self.query_one("#qpe_remove_button", Button).display = True

    @on(Button.Pressed)
    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "launch_train_btn": self._launch_training()
        elif event.button.id == "undo_change_btn": self._undo_last_change()
        elif event.button.id == "save_as_preset_btn": self.app.run_worker(self._handle_save_as_preset(), exclusive=True)
        elif event.button.id == "import_preset_btn": self.app.run_worker(self._handle_import_preset(), exclusive=True)
        elif event.button.id == "edit_preset_btn": self.app.run_worker(self._handle_edit_preset(), exclusive=True)
        elif event.button.id == "delete_preset_btn": self.app.run_worker(self._handle_delete_preset(), exclusive=True)
        elif event.button.id == "qpe_update_button": self._update_quick_param()
        elif event.button.id == "load_preset_btn": self._load_selected_preset()
        elif event.button.id == "qpe_remove_button": self._remove_quick_param()
        elif event.button.id == "qpe_reset_button": self._reset_selected_parameter()
        elif event.button.id == "save_preset_btn": self.action_save_preset()

    async def _handle_save_as_preset(self):
        user_id = self.app.ui_settings.get("user_id", "user1")
        base_name = self.view_model.base_preset_name or "new_preset"
        cleaned_base_name = re.sub(r"^(loaded_from_|continuation_of_|new_preset)", "", base_name)
        cleaned_base_name = re.sub(r"_user\d*$", "", cleaned_base_name)
        suggested_name = f"{cleaned_base_name}_{user_id}" if cleaned_base_name else f"new_preset_{user_id}"
        auto_tags = self.view_model.get_current_tags()
        result = await self.app.push_screen_wait(SavePresetDialog(auto_tags=auto_tags, suggested_name=suggested_name))
        if result:
            preset_name, tags, as_default = result
            success, error = self.view_model.save_preset(preset_name, tags, as_default)
            if success:
                self.app.notify(f"Preset '{preset_name}' saved."); self.post_message(PresetsModified())
            else:
                self.app.notify(f"Error: {error}", severity="error")

    async def _handle_import_preset(self):
        result = await self.app.push_screen_wait(ImportPresetDialog())
        if result:
            preset_name, content_str = result
            success, error_msg = self.view_model.import_preset_from_text(preset_name, content_str)
            if success:
                self.app.notify(f"Preset '{preset_name}' imported successfully.")
                self.post_message(PresetsModified())
            else:
                self.app.notify(f"Import Failed: {error_msg}", severity="error", timeout=15)

    async def _handle_edit_preset(self):
        if not self.selected_preset_key: return
        details = self.view_model.metadata_manager.get_preset_details(self.selected_preset_key)
        if details:
            result = await self.app.push_screen_wait(EditPresetDialog(details, self.view_model))
            if result:
                new_name, new_tags = result
                success, msg = self.view_model.rename_preset(self.selected_preset_key, new_name, new_tags)
                if success:
                    self.app.notify("Preset updated."); self.post_message(PresetsModified())
                else:
                    self.app.notify(f"Error: {msg}", severity="error")

    async def _handle_delete_preset(self):
        if not self.selected_preset_key: return
        prompt = f"Are you sure you want to permanently delete '{self.selected_preset_key}'?"
        confirmed = await self.app.push_screen_wait(ConfirmationDialog(prompt))
        if confirmed:
            success, msg = self.view_model.delete_preset(self.selected_preset_key)
            if success:
                self.app.notify("Preset deleted."); self.post_message(PresetsModified())
            else:
                self.app.notify(f"Error: {msg}", severity="error")
