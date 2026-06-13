# apps/tui/widgets/live_config_tree.py
from typing import Dict, Any, List, Optional, Set
import re

from textual.widgets import Tree
from textual.widgets.tree import TreeNode
from textual.containers import Vertical
from rich.text import Text

from apps.tui.ui.view_models import ConfigViewModel

class LiveConfigTreePreview(Vertical):
    """
    An interactive, read-only tree view for the live configuration,
    highlighting drafted changes from the Configuration Staging Area.
    """

    def __init__(self, view_model: ConfigViewModel, **kwargs):
        super().__init__(**kwargs)
        self.view_model = view_model
        # Caching mechanisms to prevent useless DOM re-renders on tab switches
        self._last_config_str: str = ""
        self._last_changed: frozenset = frozenset()

    def compose(self):
        yield Tree("Live Config", id="live_config_tree")

    def on_mount(self):
        self.refresh_from_view_model(force=True)

    def _build_tree(self, data: Dict[str, Any], node: TreeNode, changed_paths: Set[str], previously_expanded: Set[str]):
        node.remove_children()
        for key, value in data.items():
            current_path = f"{node.data}.{key}" if node.data else key
            is_changed = current_path in changed_paths
            is_parent_of_changed = any(p.startswith(current_path + ".") for p in changed_paths)

            if isinstance(value, (dict, list)):
                child_node = node.add(key, data=current_path)
                if is_parent_of_changed:
                    child_node.set_label(Text(key, style="yellow"))

                if isinstance(value, dict):
                    self._build_tree(value, child_node, changed_paths, previously_expanded)
                elif isinstance(value, list):
                    self._build_list_subtree(value, child_node, changed_paths, previously_expanded)

                if current_path in previously_expanded:
                    child_node.expand()
            else:
                label = Text(f"{key}: ")
                label.append(str(value), style="bold")
                if is_changed:
                    label.stylize("yellow")
                node.add_leaf(label, data=current_path)

    def _build_list_subtree(self, data: List[Any], node: TreeNode, changed_paths: Set[str], previously_expanded: Set[str]):
        current_path_prefix = node.data if isinstance(node.data, str) else ""
        for index, item in enumerate(data):
            item_path = f"{current_path_prefix}.{index}"
            is_changed = item_path in changed_paths
            is_parent_of_changed = any(p.startswith(item_path + ".") for p in changed_paths)

            if isinstance(item, dict):
                sub_node = node.add(f"[{index}]", data=item_path)
                if is_parent_of_changed:
                    sub_node.set_label(Text(f"[{index}]", style="yellow"))
                self._build_tree(item, sub_node, changed_paths, previously_expanded)
                if item_path in previously_expanded:
                    sub_node.expand()
            else:
                label = Text(f"[{index}]: ")
                label.append(str(item), style="bold")
                if is_changed:
                    label.stylize("yellow")
                node.add_leaf(label, data=item_path)

    def refresh_from_view_model(self, force: bool = False):
        import hashlib, json
        from src.utils.general_utils import robust_json_encoder
        try:
            # OPTIMIZATION: Fast hash comparison instead of deep string evaluation
            _json = json.dumps(self.view_model.live_config_dict, sort_keys=True, default=robust_json_encoder)
            current_config_str = hashlib.md5(_json.encode()).hexdigest()
        except Exception:
            current_config_str = str(self.view_model.live_config_dict)
        current_changed = frozenset(self.view_model.changed_paths)

        # PERFORMANCE FIX: Abort rebuild if the data hasn't mutated
        if not force and self._last_config_str == current_config_str and self._last_changed == current_changed:
            return

        self._last_config_str = current_config_str
        self._last_changed = current_changed

        tree = self.query_one("#live_config_tree", Tree)
        expanded_nodes = self.get_expanded_node_paths()
        root = tree.root
        root.data = ""

        if self.view_model.live_config_dict:
            self._build_tree(self.view_model.live_config_dict, root, self.view_model.changed_paths, expanded_nodes)
            root.expand()
            for node in root.children:
                if node.data in expanded_nodes:
                    node.expand()
        else:
            tree.clear()
            root.add_leaf("No configuration loaded.")

    def expand_and_scroll_to_path(self, path: str):
        node = self._find_node_by_path(path)
        if node:
            self._reveal_node(node)
            self.query_one("#live_config_tree", Tree).scroll_to_node(node)

    def _find_node_by_path(self, path: str) -> Optional[TreeNode]:
        def search(node: TreeNode) -> Optional[TreeNode]:
            if isinstance(node.data, str) and node.data == path: return node
            for child in node.children:
                found = search(child)
                if found: return found
            return None
        return search(self.query_one("#live_config_tree", Tree).root)

    def _reveal_node(self, node: TreeNode):
        current = node
        while current.parent:
            current = current.parent
            current.expand()

    def get_expanded_node_paths(self) -> Set[str]:
        expanded_paths = set()
        tree = self.query_one("#live_config_tree", Tree)
        def traverse(node: TreeNode):
            if node.is_expanded and isinstance(node.data, str) and node.data:
                expanded_paths.add(node.data)
            for child in node.children: traverse(child)
        traverse(tree.root)
        return expanded_paths
