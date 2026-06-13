# apps/tui/tabs/server_tab.py
import shlex
import os
import yaml
from typing import List, Optional, Dict, Any, Tuple

from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import Button, Static, Select, RichLog, Label, DataTable, Input
from textual.message import Message
from textual.binding import Binding
from textual.reactive import reactive
from textual import on
from rich.text import Text

from apps.tui.widgets.modal_dialogs import InputDialog

class SafeDict(dict):
    """Prevents crashes if the YAML template has keys not in server_parameters."""
    def __missing__(self, key): return f"MISSING_{key}"

class ServerTab(Vertical):
    # Hotkeys: active when the tab or its children have focus
    BINDINGS = [Binding("ctrl+j", "copy_server_log", "Copy Server Log")]

    # Allow the tab to be focusable so hotkeys are active when clicking the background
    can_focus = True

    DEFAULT_CSS = """
    ServerTab {
        height: 100%;
        width: 100%;
        padding: 1;
        overflow: hidden;
    }
    #server-top-panel {
        height: 3;
        layout: horizontal;
        align: left middle;
        margin-bottom: 1;
        width: 100%;
    }
    #active_label {
        width: auto;
        margin-right: 2;
        content-align: left middle;
    }
    #model_select {
        width: 1fr;
        min-width: 20;
    }

    /* Fixed-width buttons override the 100% width from base.tcss */
    ServerTab .top-bar-btn {
        width: auto;
        min-width: 12;
        padding: 0 1;
        margin-left: 1;
    }

    #command_preview_log {
        height: 7;
        border: round $primary;
        background: $surface;
        margin-bottom: 1;
    }

    #server-main-content {
        height: 1fr;
        margin-bottom: 1;
    }

    #server_params_table {
        width: 1fr;
        height: 100%;
        border: round $primary;
    }

    #server-editor-panel {
        width: 40;
        margin-left: 1;
        border: round $secondary;
        padding: 1;
    }

    #server_editor_param_path {
        margin-bottom: 1;
        color: $text-muted;
    }

    #server_editor_update_button {
        margin-top: 1;
        width: 100%;
    }

    #server_log {
        height: 1fr;
        border: round $primary;
    }
    """

    class StartServer(Message):
        def __init__(self, command_list: List[str], work_dir: Optional[str] = None, env_vars: Optional[Dict[str, str]] = None):
            super().__init__()
            self.command_list = command_list
            self.work_dir = work_dir
            self.env_vars = env_vars

    class StopServer(Message):
        def __init__(self, pid_to_kill: Optional[int] = None):
            super().__init__()
            self.pid_to_kill = pid_to_kill

    class ModelSelected(Message):
        def __init__(self, model_name: str, model_config: Dict[str, Any]):
            super().__init__()
            self.model_name = model_name
            self.model_config = model_config

    current_params: reactive[Dict[str, Any]] = reactive({})

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._is_ready = False
        self._editing_key = None
        self._last_notified_model = None

    def compose(self) -> ComposeResult:
        with Horizontal(id="server-top-panel"):
            yield Label("Active Model:", id="active_label")
            yield Select([("Loading...", "")], id="model_select", allow_blank=False)
            yield Button("Start", id="start_server_btn", variant="success", classes="top-bar-btn")
            yield Button("Stop", id="stop_server_btn", variant="error", disabled=True, classes="top-bar-btn")
            yield Button("Save", id="save_model_as_btn", classes="top-bar-btn")

        cmd_log = RichLog(id="command_preview_log", wrap=True, markup=True)
        cmd_log.border_title = "COMMAND PREVIEW"
        yield cmd_log

        with Horizontal(id="server-main-content"):
            params_table = DataTable(id="server_params_table", cursor_type="row")
            params_table.border_title = "PARAMETERS"
            yield params_table

            with Vertical(id="server-editor-panel", classes="-hidden") as sep:
                sep.border_title = "EDIT VALUE"
                yield Static("", id="server_editor_param_path")
                yield Input(id="server_editor_param_value")
                yield Button("Update", id="server_editor_update_button", variant="success")

        out_log = RichLog(id="server_log", highlight=True, markup=True, auto_scroll=True, wrap=True)
        out_log.border_title = "SERVER OUTPUT"
        yield out_log

    def on_mount(self) -> None:
        """Initializes the tab and performs a silent initial load."""
        self._populate_model_list()
        self._force_initial_load()
        # Delay 'ready' status to avoid startup event flurry
        self.call_later(self._set_ready)
        self.query_one("#server_params_table").focus()

    def _set_ready(self):
        self._is_ready = True

    def _populate_model_list(self) -> None:
        """Loads available models and sets initial value without firing global events."""
        model_names = self.app.model_manager.get_available_model_names()
        select = self.query_one("#model_select", Select)

        if not model_names:
            select.set_options([("No models found", "")])
            select.disabled = True
            return

        select.set_options([(name, name) for name in model_names])

        last_model = self.app.ui_settings.get('last_selected_model')
        initial_value = last_model if last_model in model_names else model_names[0]

        select.value = initial_value

    def _force_initial_load(self):
        """Dispatches the first ModelSelected message silently to sync services."""
        current_val = self.query_one("#model_select").value
        if isinstance(current_val, str) and current_val != Select.BLANK:
            model_config = self.app.model_manager.get_model_config(current_val)
            if model_config:
                self._last_notified_model = current_val
                self.post_message(self.ModelSelected(current_val, model_config))
                self._populate_params_table(model_config.get("server_parameters", {}))
                self.current_params = { k: v.get("default") for k, v in model_config.get("server_parameters", {}).items() }

    @on(Select.Changed, "#model_select")
    def on_model_changed(self, event: Select.Changed) -> None:
        """Handles manual model changes with redundancy guards."""
        if not self._is_ready:
            return

        if isinstance(event.value, str) and event.value != Select.BLANK:
            # STOP redundant logic if the same model is selected
            if self._last_notified_model == event.value:
                return

            model_config = self.app.model_manager.get_model_config(event.value)
            if model_config:
                self._last_notified_model = event.value
                self.post_message(self.ModelSelected(event.value, model_config))
                params = model_config.get("server_parameters", {})
                self._populate_params_table(params)
                self.current_params = { k: v.get("default") for k, v in params.items() }

    def _populate_params_table(self, params_config: Dict[str, Any]):
        table = self.query_one("#server_params_table", DataTable)
        table.clear()
        if not table.columns:
            table.add_column("Parameter", key="name")
            table.add_column("Value", key="value")
        for name, details in params_config.items():
            table.add_row(name, str(details.get("default", "")), key=name)

    def watch_current_params(self, new_params: Dict[str, Any]):
        table = self.query_one("#server_params_table")
        for k, v in new_params.items():
            try: table.update_cell(k, "value", str(v))
            except: pass
        self._update_command_preview()

    def _get_rendered_command(self) -> Tuple[List[str], Optional[str]]:
        """Calculates the full command string and the target directory."""
        model_name = self.query_one("#model_select").value
        if not isinstance(model_name, str): return [], None

        model_config = self.app.model_manager.get_model_config(model_name)
        template = model_config.get("server_command_template")
        if not template: return [], None

        try:
            merge_data = SafeDict(**model_config)
            merge_data.update(self.current_params)

            clean_template = " ".join(template.split())
            rendered_base = clean_template.format(**merge_data)
            command_parts = shlex.split(rendered_base)

            conda_env = self.current_params.get("conda_env", "").strip()
            if conda_env:
                # Ordering: conda run -n <env> --no-capture-output <server_binary>
                command_parts = ["conda", "run", "-n", conda_env, "--no-capture-output"] + command_parts

            work_dir = self.current_params.get("work_dir", "").strip()
            return command_parts, (work_dir if work_dir else None)
        except Exception as e:
            return [f"Error: {e}"], None

    def _update_command_preview(self):
        log = self.query_one("#command_preview_log")
        log.clear()
        cmd_list, work_dir = self._get_rendered_command()
        if not cmd_list: return

        if work_dir:
            log.write(f"[dim]CD: {work_dir}[/dim]")

        log.write(shlex.join(cmd_list))

    def on_data_table_row_selected(self, event: "DataTable.RowSelected"):
        param_name = event.row_key.value
        if not param_name: return
        self._editing_key = param_name
        editor = self.query_one("#server-editor-panel")
        editor.remove_class("-hidden")
        self.query_one("#server_editor_param_path").update(f"Editing: {param_name}")
        self.query_one("#server_editor_param_value").value = str(self.current_params.get(param_name, ""))
        self.query_one("#server_editor_param_value").focus()

    @on(Button.Pressed)
    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "start_server_btn":
            self._start_server()
        elif event.button.id == "stop_server_btn":
            self.post_message(self.StopServer())
        elif event.button.id == "save_model_as_btn":
            # worker required for InputDialog pause
            self.run_worker(self._handle_save_new_model())
        elif event.button.id == "server_editor_update_button":
            if self._editing_key:
                updated = dict(self.current_params)
                updated[self._editing_key] = self.query_one("#server_editor_param_value").value
                self.current_params = updated
                self.query_one("#server-editor-panel").add_class("-hidden")
                self._editing_key = None
                self.query_one("#server_params_table").focus()

    async def _handle_save_new_model(self):
        """Worker to handle the Save-As dialog and YAML file generation."""
        model_name = self.query_one("#model_select").value
        if not isinstance(model_name, str): return

        new_name = await self.app.push_screen_wait(InputDialog("Save Model Config As:", f"{model_name}_opt"))
        if not new_name: return

        try:
            base_config = self.app.model_manager.get_model_config(model_name).copy()
            base_config["model_name"] = new_name

            for key, val in self.current_params.items():
                if key in base_config.get("server_parameters", {}):
                    if str(val).isdigit():
                        base_config["server_parameters"][key]["default"] = int(val)
                    else:
                        base_config["server_parameters"][key]["default"] = val

            safe_filename = "".join([c for c in new_name if c.isalnum() or c in (' ', '.', '_', '-')]).strip().replace(' ', '_')
            save_path = os.path.join("workspace/models", f"{safe_filename}.yaml")

            with open(save_path, 'w', encoding='utf-8') as f:
                yaml.dump(base_config, f, sort_keys=False, indent=2)

            self.app.notify(f"Model saved: {safe_filename}.yaml")
            self.app.model_manager.scan_and_load_models()

            # Repopulate options silently then trigger the load with valid guards
            self._is_ready = False
            self._populate_model_list()
            self.call_later(self._set_ready)

            self.query_one("#model_select").value = new_name

        except Exception as e:
            self.app.notify(f"Save failed: {e}", severity="error")

    def _start_server(self):
        cmd_list, work_dir = self._get_rendered_command()
        if cmd_list:
            # FIX: Clear log here on button press, NOT in update_server_status
            # This ensures feedback is immediate and not overwritten by 'is_running' signal
            self.query_one("#server_log").clear()
            self.query_one("#server_log").write("[yellow]System:[/] Initiating environment and binary...")

            self.post_message(self.StartServer(cmd_list, work_dir=work_dir))

    def update_server_status(self, is_running: bool, status_text: Optional[str] = None) -> None:
        self.query_one("#start_server_btn").disabled = is_running
        self.query_one("#stop_server_btn").disabled = not is_running
        self.query_one("#save_model_as_btn").disabled = is_running
        # Note: .clear() was removed from here to stop startup flickering

    def add_log_line(self, line: str, is_stderr: bool):
        self.query_one("#server_log").write(Text(line, style="dim") if is_stderr else line)

    def action_copy_server_log(self) -> None:
        log_widget = self.query_one("#server_log")
        log_lines = ["".join(segment.text for segment in strip._segments) for strip in log_widget.lines]
        if log_lines:
            self.app.copy_to_clipboard("\n".join(log_lines))
            self.app.notify("Server log copied.")
