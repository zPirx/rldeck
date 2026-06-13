# tests/tui/test_critical_flow.py

import pytest
from pathlib import Path
import asyncio
from unittest.mock import patch
from typing import Generator

from textual.widgets import TabbedContent, Tree, Static, DataTable
from textual.widgets.tree import TreeNode
from textual.coordinate import Coordinate
from rich.text import Text

from apps.tui.app import TrainingApp
from apps.tui.tabs.live_session_tab import LiveSessionTab

# Mark all tests in this file as asyncio
pytestmark = pytest.mark.asyncio

def walk_all_nodes(node: TreeNode) -> Generator[TreeNode, None, None]:
    """A generator to recursively walk all nodes in a tree."""
    yield node
    for child in node.children:
        yield from walk_all_nodes(child)

async def get_node_label_by_path(tree: Tree, path: str) -> str | None:
    for node in walk_all_nodes(tree.root):
        if isinstance(node.data, str) and node.data == path:
            return node.label.plain
    return None

@pytest.mark.asyncio
async def test_parameter_update_and_ui_sync():
    """
    An isolated test to verify the core UI update logic after a parameter change.
    """
    with patch("tui_app.services.workspace_service.WorkspaceService.load_ui_settings", return_value=None):
        app = TrainingApp()
        async with app.run_test(size=(120, 36)) as pilot:
            # --- Setup Phase ---
            await pilot.click("#snake")
            await pilot.pause()

            # Load a preset to populate the ViewModel
            app.view_model.load_preset("dqn_standard")

            # Get handles to the widgets we will be checking
            live_preview_tree = app.query_one("#live_config_previewer Tree")
            config_tab_tree = app.query_one("#config_tree", Tree)

            # The previous while loop was flawed. A simple pause is needed to allow
            # the UI to process the ConfigChanged message from the load_preset call.
            await pilot.pause(delay=0.1)
            # --- END FIX ---

            # --- Verification Phase 1: Initial State ---
            initial_label_preview = await get_node_label_by_path(live_preview_tree, "training.num_episodes")
            initial_label_config = await get_node_label_by_path(config_tab_tree, "training.num_episodes")

            assert initial_label_preview is not None
            assert initial_label_config is not None
            assert "2000" in initial_label_preview
            assert "2000" in initial_label_config

            # --- Action Phase: Directly update the ViewModel ---
            app.view_model.update_parameter("training.num_episodes", 9999)

            # Assert the ViewModel's internal state is correct immediately
            assert app.view_model.get_parameter("training.num_episodes") == 9999

            # Give the app time to process the resulting ConfigChanged message
            await pilot.pause()

            # --- Verification Phase 2: Final UI State ---
            final_label_preview = await get_node_label_by_path(live_preview_tree, "training.num_episodes")
            final_label_config = await get_node_label_by_path(config_tab_tree, "training.num_episodes")

            assert final_label_preview is not None
            assert "9999" in final_label_preview, "Live preview sidebar did not update."

            assert final_label_config is not None
            assert "9999" in final_label_config, "Configuration tab tree did not update."
