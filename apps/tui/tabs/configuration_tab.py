# apps/tui/tabs/configuration_tab.py
from typing import Dict, Any, List, Optional, Set
from decimal import Decimal

from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal, Grid
from textual.widgets import Button, Static, Tree, Input, Label, Select
from textual.widgets.tree import TreeNode
from textual.message import Message
from textual.binding import Binding
from textual.css.query import NoMatches
from textual import on, events
from rich.text import Text

from apps.tui.ui.view_models import ConfigViewModel
from apps.tui.ui.messages import AddToQuickParams
from src.utils.config_utils import coerce_value, adjust_value_with_keys, calculate_step_sizes

class ConfigurationTab(Vertical):
    BINDINGS =[]

    def __init__(self, view_model: ConfigViewModel, **kwargs) -> None:
        super().__init__(**kwargs)
        self.view_model = view_model
        self._search_results: List[TreeNode] =[]
        self._current_search_index: int = -1
        self.current_editing_path: Optional[str] = None
        self._step_sizes: Dict[str, Decimal] = {}
        self._search_highlights: Dict[TreeNode, Text] = {}

    def _format_value_for_display(self, value: Any) -> str:
        if isinstance(value, float):
            if 0 < abs(value) < 0.001:
                return f"{value:.8f}".rstrip('0')
            return f"{value:.4f}".rstrip('0').rstrip('.')
        return str(value)

    def compose(self) -> ComposeResult:
        yield Static("Detailed Configuration Editor", classes="sub-title")
        with Grid(id="config_search_container"):
            yield Input(placeholder="Search parameters by path...", id="config_search_input")
            yield Button("Next", id="search_next_btn", disabled=True)
        yield Static("", id="search_status")
        with Horizontal(id="config_editor_layout"):
            with Vertical(id="config_tree_container"):
                yield Tree("Config", id="config_tree")
            with Vertical(id="config_editor_panel"):
                yield Label("Select a Parameter to Edit", id="editor_title")
                yield Static("", id="editor_param_path")
                yield Input(id="editor_param_value", classes="-hidden")
                yield Select([], id="editor_param_select", classes="-hidden", allow_blank=True)
                yield Static(
                    "[dim]Use ↑/↓ to adjust. Add [b]Shift[/] for large steps or [b]Ctrl[/] for small steps.[/dim]",
                    classes="editor-help-text"
                )
                with Vertical(classes="button-bar"):
                    yield Button("Update", id="editor_update_button")
                    yield Button("Revert Draft", id="editor_reset_button", variant="warning")
                    yield Button("Add to Quick Params", id="add_to_quick_params_btn")
        with Horizontal(classes="button-bar", id="config_tab_action_bar"):
            yield Button("Revert All Draft Changes", id="config_undo_btn", variant="warning", disabled=True)

    def on_mount(self) -> None:
        self.refresh_from_view_model(is_full_refresh=True)

    @on(events.Show)
    def on_show(self, event: events.Show) -> None:
        """Forces the tree to populate if the user switches back to this tab."""
        self.refresh_from_view_model(is_full_refresh=False)

    def _set_editor_active(self, active: bool, is_changed: bool = False):
        self.query_one("#editor_param_path").display = active
        self.query_one("#editor_update_button").disabled = not active
        self.query_one("#add_to_quick_params_btn").disabled = not active
        self.query_one("#editor_reset_button").disabled = not (active and is_changed)
        self.query_one(".editor-help-text").display = active
        self.query_one("#config_undo_btn").disabled = not self.view_model.is_dirty

        if not active:
            self.query_one("#editor_title").update("Select a Parameter from the Tree")
            self.query_one("#editor_param_value").add_class("-hidden")
            self.query_one("#editor_param_select").add_class("-hidden")
        else:
            self.query_one("#editor_title").update("Edit Parameter")

    def _build_tree(self, data: Dict[str, Any], node: TreeNode, changed: Set[str], expanded: Set[str]):
        node.remove_children()
        for key, value in sorted(data.items()):
            path = f"{node.data}.{key}" if node.data else key
            is_changed = path in changed
            display_key = f"[yellow]{key}[/]" if is_changed else key
            if isinstance(value, dict):
                child = node.add(display_key, data=path)
                self._build_tree(value, child, changed, expanded)
            elif isinstance(value, list):
                child = node.add(display_key, data=path)
                self._build_list_subtree(value, child, changed, expanded)
            else:
                formatted_value = self._format_value_for_display(value)
                label = f"{key}: [b]{formatted_value}[/b]"
                if is_changed:
                    label = f"{key}: [yellow][b]{formatted_value}[/b][/yellow]"
                node.add_leaf(label, data=path)
            if path in expanded and node.children:
                node.children[-1].expand()

    def _build_list_subtree(self, data: List[Any], node: TreeNode, changed: Set[str], expanded: Set[str]):
        prefix = node.data or ""
        for i, item in enumerate(data):
            path = f"{prefix}.{i}"
            is_changed = path in changed
            display_index = f"[yellow][{i}][/]" if is_changed else f"[{i}]"
            if isinstance(item, dict):
                sub = node.add(display_index, data=path)
                self._build_tree(item, sub, changed, expanded)
                if path in expanded:
                    sub.expand()
            else:
                formatted_value = self._format_value_for_display(item)
                label = f"[{i}]: [b]{formatted_value}[/b]"
                if is_changed:
                    label = f"[{i}]: [yellow][b]{formatted_value}[/b][/yellow]"
                node.add_leaf(label, data=path)

    def refresh_from_view_model(self, is_full_refresh: bool = False):
        try:
            tree = self.query_one(Tree)
            expanded = self.get_expanded_node_paths()
            root = tree.root
            root.data = ""
            if self.view_model.live_config_dict:
                self._build_tree(self.view_model.live_config_dict, root, self.view_model.changed_paths, expanded)
                root.expand()
                for node in root.children:
                    node.expand()
            else:
                tree.clear()
                root.add_leaf("No configuration loaded.")

            self.query_one("#config_undo_btn").disabled = not self.view_model.is_dirty

            if is_full_refresh:
                self._set_editor_active(False)
                self.query_one("#config_search_input").value = ""
                self.query_one("#search_status").update("")
                self.current_editing_path = None
        except NoMatches:
            pass

    def on_tree_node_selected(self, event: Tree.NodeSelected) -> None:
        node = event.node
        path = node.data
        self.current_editing_path = None
        if (not node.children) and isinstance(path, str):
            value = self.view_model.get_parameter(path)
            if value is None: self._set_editor_active(False); return
        else: self._set_editor_active(False); return

        is_changed = path in self.view_model.changed_paths
        self._set_editor_active(True, is_changed=is_changed)
        self.current_editing_path = path
        original_value = self.view_model._get_nested_dict(self.view_model._last_saved_config_dict, path)
        self._step_sizes = calculate_step_sizes(str(original_value))

        self.query_one("#editor_param_path").update(f"[b]Path:[/b] {path}")
        self.query_one("#editor_param_value").add_class("-hidden")
        self.query_one("#editor_param_select").add_class("-hidden")

        options: Optional[List[str]] = None; select_value = str(value)
        if path.endswith("algorithm"): options = self.view_model.get_available_algorithms()
        elif path.endswith("ruleset_id") or path.endswith("ruleset"): options = self.view_model.get_available_rulesets()
        elif path.endswith("grid_size"): options = self.view_model.get_available_grid_sizes()
        elif path.endswith("device"): options =["auto", "cpu", "gpu"]
        elif isinstance(value, bool): options, select_value = ["True", "False"], str(value)

        if options is not None:
            select = self.query_one("#editor_param_select", Select)
            select.set_options([(opt, opt) for opt in options]); select.value = select_value
            select.remove_class("-hidden"); select.focus()
        else:
            inp = self.query_one("#editor_param_value", Input)
            inp.value = str(value); inp.remove_class("-hidden"); inp.focus()

    def _update_config_param(self):
        path = self.current_editing_path
        if not path: self.app.notify("No parameter selected.", severity="warning"); return
        original_value = self.view_model.get_parameter(path); new_value_untyped: Any = None
        inp = self.query_one("#editor_param_value", Input); select = self.query_one("#editor_param_select", Select)
        if not inp.has_class("-hidden"): new_value_untyped = inp.value
        elif not select.has_class("-hidden"): new_value_untyped = str(select.value)

        final_value = coerce_value(new_value_untyped, original_value)
        success = self.view_model.update_parameter(path, final_value)
        if not success:
            self.app.notify(self.view_model.last_error, severity="error", timeout=8)
            return
        self.call_later(self._set_editor_active, False)

    def _reset_selected_parameter(self):
        path = self.current_editing_path
        if not path: return
        success = self.view_model.reset_parameter_to_original(path)
        if success:
            self.app.notify(f"Reverted draft change for '{path}'.")
            self.call_later(self._set_editor_active, False)
        else:
            self.app.notify(f"Failed to revert draft: {self.view_model.last_error}", severity="error")

    def _undo_last_change(self):
        reverted_path_list = self.view_model.undo_last_change()
        if reverted_path_list:
            self.app.notify(f"Reverted all {len(reverted_path_list)} draft changes.")
            self.current_editing_path = None
            self._set_editor_active(False)
        else:
            self.app.notify("No draft changes to revert.", severity="warning")

    def on_key(self, event: events.Key) -> None:
        if not self.query_one("#editor_update_button").disabled:
            focused_widget = self.app.focused
            if focused_widget and focused_widget.id in["editor_param_value", "editor_param_select"]:
                if "up" in event.name or "down" in event.name:
                    widget = focused_widget
                    current_value_str = str(widget.value)
                    new_value_str = adjust_value_with_keys(current_value_str, event.name, self._step_sizes)
                    if new_value_str is not None and new_value_str != current_value_str:
                        widget.value = new_value_str
                        if isinstance(widget, Input): widget.action_end()
                        event.prevent_default(); event.stop()

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "editor_update_button": self._update_config_param()
        elif event.button.id == "editor_reset_button": self._reset_selected_parameter()
        elif event.button.id == "search_next_btn": self._cycle_search_results()
        elif event.button.id == "config_undo_btn": self._undo_last_change()
        elif event.button.id == "add_to_quick_params_btn":
            if self.current_editing_path: self.post_message(AddToQuickParams(self.current_editing_path))
            else: self.app.notify("No parameter is selected in the editor.", severity="warning")

    def on_input_submitted(self, event: Input.Submitted):
        if event.input.id == "editor_param_value": self._update_config_param()
        elif event.input.id == "config_search_input": self._cycle_search_results()

    def on_input_changed(self, event: Input.Changed):
        if event.input.id == "config_search_input": self._perform_search(event.value)

    def _perform_search(self, query: str):
        for node, original_label in self._search_highlights.items():
            try:
                if node.tree and node.parent: node.set_label(original_label)
            except Exception: pass
        self._search_highlights.clear()

        self._search_results.clear()
        self._current_search_index = -1
        tree, status = self.query_one(Tree), self.query_one("#search_status")
        self.query_one("#search_next_btn").disabled = True

        if not query:
            status.update(""); return

        def search_node(node: TreeNode):
            if (not node.children) and isinstance(node.data, str) and query.lower() in node.data.lower():
                self._search_results.append(node)
            for child in node.children:
                search_node(child)
        search_node(tree.root)

        for node in self._search_results:
            original_label = node.label
            self._search_highlights[node] = original_label
            highlighted_label = Text(original_label.plain, style="on #F2B705 black")
            node.set_label(highlighted_label)

        if self._search_results:
            status.update(f"Found {len(self._search_results)} match(es). Press 'Next' to cycle.")
            self.query_one("#search_next_btn").disabled = False
        else:
            status.update("No matches found.")

    def _cycle_search_results(self):
        if not self._search_results: return
        self._current_search_index = (self._current_search_index + 1) % len(self._search_results)
        self._focus_search_result(self._current_search_index)
        self.query_one("#search_status").update(f"Showing result {self._current_search_index + 1} of {len(self._search_results)}.")

    def _focus_search_result(self, index: int):
        tree = self.query_one(Tree)
        node_to_show = self._search_results[index]
        paths_to_keep_open = set()
        for result_node in self._search_results:
            current = result_node
            while current.parent:
                paths_to_keep_open.add(current.data)
                current = current.parent
        def collapse_irrelevant(node: TreeNode):
            if node.data and node.data not in paths_to_keep_open:
                node.collapse()
            for child in node.children:
                collapse_irrelevant(child)
        collapse_irrelevant(tree.root)
        current = node_to_show
        while current.parent:
            current.parent.expand()
            current = current.parent
        tree.scroll_to_node(node_to_show, animate=True)
        tree.select_node(node_to_show)

    def get_expanded_node_paths(self) -> Set[str]:
        paths = set(); tree = self.query_one(Tree)
        def traverse(node: TreeNode):
            if node.is_expanded and isinstance(node.data, str): paths.add(node.data)
            for child in node.children: traverse(child)
        traverse(tree.root)
        return paths

    def set_expanded_nodes(self, paths: List[str]):
        tree, path_set = self.query_one(Tree), set(paths)
        def traverse(node: TreeNode):
            if isinstance(node.data, str) and node.data in path_set: node.expand()
            for child in node.children: traverse(child)
        self.call_after_refresh(lambda: traverse(tree.root))
