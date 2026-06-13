import json
import re
import yaml
import os
from typing import Dict, Any, Optional, Tuple, List, Type, TypeVar, Generic
from pydantic import BaseModel

from textual.app import ComposeResult
from textual.screen import ModalScreen
from textual.containers import Vertical, Grid, Horizontal
from textual.widgets import Button, Static, Select, Input, Label, DataTable, Checkbox, TextArea, DirectoryTree
from textual.message import Message
from textual import on
from textual.binding import Binding
from textual.widgets.tree import TreeNode

from apps.tui.ui.view_models import ConfigViewModel

T = TypeVar("T")

class DialogWithNavigation(ModalScreen[T], Generic[T]):
    BINDINGS =[
        Binding("left", "focus_previous", "Focus Previous", show=False),
        Binding("right", "focus_next", "Focus Next", show=False),
    ]

class FileSelectionDialog(DialogWithNavigation[Optional[str]]):
    def __init__(self, prompt: str, start_path: str, extension: str = ".yaml", **kwargs):
        super().__init__(**kwargs)
        self.prompt = prompt
        self.start_path = start_path
        self.extension = extension
        self.tree_state_key = f"dir_tree_state_{start_path.replace('/', '_')}"

    def compose(self) -> ComposeResult:
        with Grid(id="dialog"):
            yield Static(self.prompt, classes="dialog-title")
            yield DirectoryTree(self.start_path, id="file_tree")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Cancel", variant="error", id="cancel")

    def on_mount(self) -> None:
        self.call_after_refresh(self._apply_expanded_state)

    def _get_expanded_paths(self) -> List[str]:
        tree = self.query_one(DirectoryTree)
        expanded_paths =[]
        def traverse(node: "TreeNode"):
            if node.is_expanded and node.data: expanded_paths.append(str(node.data.path))
            for child in node.children: traverse(child)
        traverse(tree.root)
        return expanded_paths

    def _apply_expanded_state(self):
        tree = self.query_one(DirectoryTree)
        expanded_paths = self.app.ui_settings.get(self.tree_state_key,[])
        if not expanded_paths: return
        nodes_to_expand =[]
        def find_nodes_by_path(node: "TreeNode"):
            if node.data and str(node.data.path) in expanded_paths: nodes_to_expand.append(node)
            for child in node.children: find_nodes_by_path(child)
        find_nodes_by_path(tree.root)
        for node in nodes_to_expand: node.expand()

    def on_directory_tree_file_selected(self, event: DirectoryTree.FileSelected):
        if event.path.suffix == self.extension:
            self.app.ui_settings[self.tree_state_key] = self._get_expanded_paths()
            self.dismiss(str(event.path))

    def on_button_pressed(self, event: Button.Pressed):
        self.app.ui_settings[self.tree_state_key] = self._get_expanded_paths()
        self.dismiss(None)

class InputDialog(DialogWithNavigation[Optional[str]]):
    def __init__(self, prompt: str, initial: str = "", **kwargs):
        super().__init__(**kwargs); self.prompt = prompt; self.initial = initial
    def compose(self) -> ComposeResult:
        with Grid(id="dialog"):
            yield Static(self.prompt, id="input_prompt"); yield Input(value=self.initial, id="input_field")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Confirm", variant="success", id="confirm"); yield Button("Cancel", variant="error", id="cancel")
    def on_mount(self) -> None: self.query_one("#input_field", Input).focus()
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "confirm": self.dismiss(self.query_one("#input_field", Input).value)
        else: self.dismiss(None)
    def on_input_submitted(self, event: Input.Submitted) -> None: self.dismiss(event.value)

class ConfirmationDialog(DialogWithNavigation[bool]):
    def __init__(self, prompt: str, **kwargs):
        super().__init__(**kwargs); self.prompt = prompt
    def compose(self) -> ComposeResult:
        with Grid(id="dialog"):
            yield Static(self.prompt, id="confirm_prompt")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Proceed", variant="success", id="proceed"); yield Button("Cancel", variant="error", id="cancel")
    def on_mount(self) -> None: self.query_one("#cancel", Button).focus()
    def on_button_pressed(self, event: Button.Pressed) -> None: self.dismiss(event.button.id == "proceed")

class SavePresetDialog(DialogWithNavigation[Optional[Tuple[str, str, bool]]]):
    def __init__(self, auto_tags: List[str], suggested_name: str, **kwargs):
        super().__init__(**kwargs); self.auto_tags = auto_tags; self.suggested_name = suggested_name
    def compose(self) -> ComposeResult:
        tags_str = ", ".join(self.auto_tags)
        with Grid(id="dialog"):
            yield Static("Save Current Configuration", classes="dialog-title")
            yield Label("Preset Name:", classes="label"); yield Input(value=self.suggested_name, id="preset_name_input")
            yield Label("Tags (auto-generated, editable):", classes="label"); yield Input(value=tags_str, id="preset_tags_input")
            yield Checkbox("Save as Default Preset (in configs/)", id="save_as_default_checkbox")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Save", variant="success", id="save_button"); yield Button("Cancel", variant="default", id="cancel_button")
    def on_mount(self) -> None: self.query_one("#preset_name_input").focus()
    def _confirm_save(self) -> None:
        name = self.query_one("#preset_name_input").value.strip(); tags = self.query_one("#preset_tags_input").value.strip()
        as_default = self.query_one("#save_as_default_checkbox").value
        if not name: self.app.notify("Preset name cannot be empty.", severity="error"); return
        self.dismiss((name, tags, as_default))
    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "save_button": self._confirm_save()
        else: self.dismiss(None)
    def on_input_submitted(self, event: Input.Submitted) -> None: self._confirm_save()

class EditPresetDialog(DialogWithNavigation[Optional[Tuple[str, str]]]):
    def __init__(self, preset_details: Dict[str, Any], view_model: ConfigViewModel, **kwargs):
        super().__init__(**kwargs); self.details = preset_details; self.view_model = view_model
    def compose(self) -> ComposeResult:
        tags_json = self.details.get('tags'); tags_list = json.loads(tags_json or '[]')
        tags_str = ", ".join(tags_list)
        with Grid(id="dialog"):
            yield Static("Edit Preset Details", classes="dialog-title")
            yield Label("Preset Name:", classes="label"); yield Input(value=self.details['name'], id="preset_name_input")
            yield Label("Tags (comma-separated):", classes="label"); yield Input(value=tags_str, id="preset_tags_input")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Update", variant="success", id="update_button"); yield Button("Auto Tag", variant="warning", id="auto_tag_button"); yield Button("Cancel", variant="default", id="cancel_button")
    def on_mount(self) -> None: self.query_one("#preset_name_input").focus()
    def _confirm_update(self):
        name = self.query_one("#preset_name_input").value.strip(); tags = self.query_one("#preset_tags_input").value.strip()
        if not name: self.app.notify("Preset name cannot be empty.", severity="error"); return
        self.dismiss((name, tags))
    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "update_button": self._confirm_update()
        elif event.button.id == "auto_tag_button":
            try:
                with open(self.details['filepath'], 'r') as f: content = yaml.safe_load(f)
                new_tags = self.view_model.generate_tags_from_config(content)
                self.query_one("#preset_tags_input").value = ", ".join(new_tags)
                self.app.notify("Tags have been auto-populated.")
            except (IOError, yaml.YAMLError) as e: self.app.notify(f"Error reading preset file: {e}", severity="error")
        else: self.dismiss(None)
    def on_input_submitted(self, event: Input.Submitted) -> None: self._confirm_update()

class ImportPresetDialog(DialogWithNavigation[Optional[Tuple[str, str]]]):
    DEFAULT_CSS = """
    ImportPresetDialog > #dialog_large { width: 100; height: 80%; }
    #import_content_area { height: 1fr; margin-top: 1; }
    """
    def compose(self) -> ComposeResult:
        with Vertical(id="dialog_large"):
            yield Static("Import New Preset from Text", classes="dialog-title")
            yield Label("New Preset Name:", classes="label"); yield Input(placeholder="e.g., my_new_rainbow_agent", id="import_preset_name_input")
            yield Label("Paste YAML/JSON content below (Ctrl+Shift+V in most terminals):", classes="label")
            yield TextArea(language="yaml", theme="monokai", id="import_content_area")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Import", variant="success", id="import_button"); yield Button("Cancel", variant="error", id="cancel_button")
    def on_mount(self) -> None: self.query_one("#import_preset_name_input").focus()
    def _confirm_import(self):
        name = self.query_one("#import_preset_name_input").value.strip(); content = self.query_one("#import_content_area").text
        if not name: self.app.notify("Preset name cannot be empty.", severity="error"); return
        if not content.strip(): self.app.notify("Preset content cannot be empty.", severity="error"); return
        self.dismiss((name, content))
    @on(TextArea.Changed)
    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if event.text_area.id != "import_content_area": return
        name_input = self.query_one("#import_preset_name_input", Input)
        if name_input.value: return
        try:
            content = yaml.safe_load(event.text_area.text)
            if isinstance(content, dict):
                description = content.get("metadata", {}).get("user_description", "")
                if description:
                    s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', description); s2 = re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()
                    s3 = re.sub(r'[\s\W]+', '_', s2); s4 = re.sub(r'__+', '_', s3).strip('_'); name_input.value = s4[:50]
        except (yaml.YAMLError, TypeError): pass
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "import_button": self._confirm_import()
        else: self.dismiss(None)
    @on(Input.Submitted, "#import_preset_name_input")
    def on_input_submitted(self, event: Input.Submitted): self._confirm_import()

class AddRuleDialog(DialogWithNavigation[bool]):
    def __init__(self, view_model: ConfigViewModel, **kwargs):
        super().__init__(**kwargs); self.view_model = view_model; self.selected_rule_name: Optional[str] = None
        self.current_schema: Optional[Type[BaseModel]] = None
    def compose(self) -> ComposeResult:
        with Grid(id="dialog"):
            yield Static("Add New Rule", classes="dialog-title")
            yield Label("Rule Type:", classes="label"); rule_names = self.view_model.get_available_rules()
            yield Select([(name, name) for name in rule_names], id="rule_name_select", prompt="Select a rule...")
            with Vertical(id="rule_params_container"): yield Static("Select a rule type to see its parameters.", classes="placeholder")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Add Rule", variant="success", id="add_button"); yield Button("Cancel", variant="default", id="cancel_button")
    def on_select_changed(self, event: Select.Changed):
        if event.control.id == "rule_name_select":
            self.selected_rule_name = str(event.value); self.current_schema = self.view_model.get_rule_schema(self.selected_rule_name)
            container = self.query_one("#rule_params_container"); container.remove_children()
            if self.current_schema:
                fields = self.current_schema.model_fields
                if not fields: container.mount(Static("This rule has no parameters.", classes="placeholder"))
                else:
                    for field_name, field_info in fields.items():
                        container.mount(Label(f"{field_name}:", classes="label"))
                        container.mount(Input(placeholder=str(field_info.default), id=f"param_{field_name}", value=str(field_info.default)))
            else: container.mount(Static("Could not load schema for this rule.", classes="error"))
    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "add_button": self.submit_form()
        elif event.button.id == "cancel_button": self.dismiss(False)
    @on(Input.Submitted)
    def on_input_submitted(self, event: Input.Submitted) -> None: self.submit_form()
    def submit_form(self):
        if not self.selected_rule_name or not self.current_schema: self.app.notify("Please select a valid rule type.", severity="error"); return
        params: Dict[str, Any] = {}
        try:
            for field_name, field_info in self.current_schema.model_fields.items():
                input_widget = self.query_one(f"#param_{field_name}", Input); value_str = input_widget.value
                if field_info.annotation is int: params[field_name] = int(value_str)
                elif field_info.annotation is float: params[field_name] = float(value_str)
                elif field_info.annotation is bool: params[field_name] = value_str.lower() in['true', '1', 'yes']
                else: params[field_name] = value_str
            validated_params = self.current_schema(**params)
            self.view_model.add_rule(self.selected_rule_name, validated_params.model_dump()); self.dismiss(True)
        except ValueError as e: self.app.notify(f"Invalid parameter value: {e}", severity="error")
        except Exception as e: self.app.notify(f"An error occurred: {e}", severity="error")

class DeleteRunDialog(DialogWithNavigation[Optional[Tuple[bool, bool]]]):
    """Dialog for confirming deletion of one or multiple runs."""
    def __init__(self, run_count: int, **kwargs):
        super().__init__(**kwargs)
        self.run_count = run_count

    def compose(self) -> ComposeResult:
        with Grid(id="dialog"):
            title = f"Delete {self.run_count} Run{'s' if self.run_count > 1 else ''}?"
            yield Static(title, classes="dialog-title")
            yield Checkbox("Delete associated folders from hard drive", id="delete_disk_chk", value=True)
            with Horizontal(classes="dialog-buttons"):
                yield Button("Proceed", variant="error", id="proceed")
                yield Button("Cancel", variant="default", id="cancel")

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "proceed":
            self.dismiss((True, self.query_one("#delete_disk_chk").value))
        else:
            self.dismiss(None)

class CleanOrphansDialog(DialogWithNavigation[bool]):
    """Dialog for confirming the cleanup of orphaned folders."""
    def compose(self) -> ComposeResult:
        with Grid(id="dialog"):
            yield Static("Clear Orphaned Folders?", classes="dialog-title")
            yield Static("This will scan your 'output/' directory and permanently delete any run folders that are not registered in the database.\n\nThis safely frees up space from crashed or manually interrupted training sessions.", classes="dim-text")
            with Horizontal(classes="dialog-buttons"):
                yield Button("Proceed", variant="warning", id="proceed")
                yield Button("Cancel", variant="default", id="cancel")

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "proceed":
            self.dismiss(True)
        else:
            self.dismiss(False)
