# tests/tui/test_e2e_workflow.py
# tests/tui/test_e2e_workflow.py

import pytest
from pathlib import Path
import asyncio
from unittest.mock import patch

from textual.widgets import TabbedContent, Tree, Static, DataTable, Button
from textual.widgets.tree import TreeNode
from textual.coordinate import Coordinate
from rich.text import Text

from apps.tui.app import TrainingApp
from apps.tui.tabs.run_setup_tab import RunSetupTab
from apps.tui.tabs.live_session_tab import LiveSessionTab
from apps.tui.tabs.configuration_tab import ConfigurationTab
from apps.tui.ui.messages import ConfigChanged

pytestmark = [pytest.mark.asyncio, pytest.mark.tui, pytest.mark.slow]

def walk_all_nodes(node: TreeNode):
    yield node
    for child in node.children:
        yield from walk_all_nodes(child)

async def get_node_label_by_path(tree: Tree, path: str) -> str | None:
    try:
        for node in walk_all_nodes(tree.root):
            if isinstance(node.data, str) and node.data == path:
                return node.label.plain
    except Exception:
        return None
    return None

@pytest.mark.asyncio
async def test_full_user_workflow(tmp_path: Path):
    with patch("tui_app.services.training_process_manager.TrainingProcessManager.start_training") as mock_start_training, \
         patch("tui_app.services.workspace_service.WorkspaceService.load_ui_settings", return_value=None):

        app = TrainingApp()

        async with app.run_test(size=(120, 36)) as pilot:
            tabs = app.query_one(TabbedContent)

            await pilot.click("#snake")
            await app.ui_update_complete_event.wait() # Wait for game UI to build
            app.ui_update_complete_event.clear()
            assert tabs.active == "run_setup_tab"

            success = app.view_model.load_preset("dqn_standard")
            assert success, "ViewModel failed to load preset directly."

            app.post_message(ConfigChanged(is_full_refresh=True, source="test"))
            await app.ui_update_complete_event.wait()
            app.ui_update_complete_event.clear()

            tabs.active = "config_tab"
            await pilot.pause(0.1)

            config_tree = app.query_one("#config_tree", Tree)
            initial_label = await get_node_label_by_path(config_tree, "training.num_episodes")
            assert initial_label and "2000" in initial_label

            node_to_select = next(n for n in walk_all_nodes(config_tree.root) if isinstance(n.data, str) and n.data == "training.num_episodes")
            config_tree.select_node(node_to_select)
            await pilot.pause()

            param_input = app.query_one("#editor_param_value")
            await pilot.click(param_input)
            await pilot.press("ctrl+a", "delete")

            await pilot.press("1")
            await pilot.press("2")
            await pilot.press("3")
            await pilot.press("4")

            await pilot.click("#editor_update_button")


            await app.ui_update_complete_event.wait()
            app.ui_update_complete_event.clear()

            live_preview_tree = app.query_one("#live_config_previewer Tree")
            updated_node_label = await get_node_label_by_path(live_preview_tree, "training.num_episodes")
            assert updated_node_label and "1234" in updated_node_label

            tabs.active = "run_setup_tab"
            await pilot.pause()
            await pilot.click("#launch_train_btn")
            await pilot.pause()

            mock_start_training.assert_called_once()
            assert tabs.active == "live_session_tab"
