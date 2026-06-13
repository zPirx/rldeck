# apps/tui/widgets/parameter_tree.py

from typing import Dict, Any, Set

from textual.widgets import Tree
from textual.widgets.tree import TreeNode
from rich.text import Text

class ParameterEditorTree(Tree):
    """
    A reusable Tree widget specifically for displaying and navigating
    nested configuration parameters, now with support for highlighting changed nodes.
    """
    def __init__(self, tree_data: Dict[str, Any], changed_paths: Set[str], **kwargs):
        super().__init__("Parameters", **kwargs)
        self.tree_data = tree_data
        self.changed_paths = changed_paths
        self.root.data = "" # Initialize root path

    def on_mount(self) -> None:
        """Populates the tree with data when the widget is mounted."""
        self._build_tree_from_dict(self.tree_data, self.root)
        self.root.expand()

    def rebuild_tree(self, new_data: Dict[str, Any], new_changed_paths: Set[str]):
        """
        Clears the existing tree and repopulates it with new data and highlights.
        """
        self.clear()
        self.root.data = ""
        self.tree_data = new_data
        self.changed_paths = new_changed_paths
        self._build_tree_from_dict(self.tree_data, self.root)
        self.root.expand()

    def _format_value_for_display(self, value: Any) -> str:
        if isinstance(value, float):
            if 0 < abs(value) < 0.001: return f"{value:.8f}".rstrip('0')
            return f"{value:.4f}".rstrip('0').rstrip('.')
        return str(value)

    def _build_tree_from_dict(self, data: Dict[str, Any], node: TreeNode):
        """Recursively builds the tree from a dictionary."""
        for key, value in data.items():
            self._add_parameter_node(node, key, value, f"{node.data}.{key}" if node.data else key)

    def _add_parameter_node(self, parent_node: TreeNode, key: str, value: Any, path: str):
        """Adds a single node (branch or leaf) to the tree, representing a parameter."""
        display_key = key.replace("_", " ").title()

        # Check if the current path or any of its children are modified.
        is_changed = path in self.changed_paths
        is_parent_of_changed = any(p.startswith(path + ".") for p in self.changed_paths)

        if isinstance(value, dict):
            child_node = parent_node.add(display_key, data={"path": path, "is_branch": True})
            if is_parent_of_changed:
                child_node.set_label(Text(display_key, style="yellow"))
            child_node.expand()
            for sub_key, sub_value in value.items():
                self._add_parameter_node(child_node, sub_key, sub_value, f"{path}.{sub_key}")
        else:
            formatted_value = self._format_value_for_display(value)
            label = Text(f"{display_key}: ")
            label.append(formatted_value, style="bold")
            if is_changed:
                label.stylize("yellow")

            parent_node.add_leaf(
                label,
                data={"path": path, "value": value, "is_branch": False}
            )
