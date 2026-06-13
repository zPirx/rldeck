# tests/tui/test_workspace_service_integration.py

# === File to overwrite: tests/tui/test_workspace_service_integration.py ===

import pytest
from pathlib import Path
import asyncio
import os
import yaml
from unittest.mock import patch, AsyncMock

from textual.widgets import TabbedContent, DataTable, Select
from textual.widgets.tree import TreeNode

from apps.tui.app import TrainingApp
from apps.tui.widgets.modal_dialogs import SavePresetDialog
from apps.tui.ui.messages import ConfigChanged

pytestmark = [pytest.mark.asyncio, pytest.mark.tui]

DUMMY_DQN_STANDARD_CONFIG = """
metadata:
  user_description: "Default DDQN+PER agent for 10x10 Snake"
  game_name: "snake"
  tags: [10x10, dqn, single, snake]
game_setup:
  ruleset: "snake_v1"
  grid_size: "10x10"
  ruleset_params: {reward_food: 10.0, reward_death: -10.0}
agent:
  type: "single"
  algorithm: "ddqn_per"
  hyperparameters:
    learning_rate: 0.00025
  model:
    type: "standard_mlp"
    body_layers: [{units: 64, activation: "relu"}]
    head_layers: [{units: 64, activation: "relu"}]
  perception:
    - type: "CoreGrid-v1"
training:
  num_episodes: 2000
  replay_buffer:
    type: "per"
    size: 100000
  batch_size: 256
  train_frequency_steps: 1
  min_buffer_for_training: 1000
"""


@pytest.mark.asyncio
async def test_save_new_preset_workflow(tmp_path: Path):
    workspace_presets_dir = tmp_path / "workspace" / "presets"
    default_config_dir = tmp_path / "configs" / "snake" / "single"
    os.makedirs(default_config_dir, exist_ok=True)

    dummy_config_path = default_config_dir / "dqn_standard.yaml"
    dummy_config_path.write_text(DUMMY_DQN_STANDARD_CONFIG)

    os.makedirs(tmp_path / "workspace", exist_ok=True)

    with patch("src.core.preset_manager._PRESET_DIRECTORIES", [str(tmp_path / "configs"), str(workspace_presets_dir)]), \
         patch("src.utils.metadata_manager.CONFIGS_DIR", tmp_path / "configs"), \
         patch("src.utils.metadata_manager.WORKSPACE_ROOT_DIR", tmp_path / "workspace"), \
         patch("tui_app.services.workspace_service.WorkspaceService.load_ui_settings", return_value=None):

        app = TrainingApp()
        async with app.run_test(size=(120, 36)) as pilot:
            await pilot.click("#snake")
            await app.ui_update_complete_event.wait()
            app.ui_update_complete_event.clear()

            app.view_model.load_preset("dqn_standard")
            app.post_message(ConfigChanged(is_full_refresh=True, source="test"))
            await app.ui_update_complete_event.wait()
            app.ui_update_complete_event.clear()

            assert app.view_model.run_config is not None
            app.view_model.update_parameter("training.num_episodes", 9999)
            assert app.view_model.is_dirty

            success, error = app.view_model.save_preset("my_test_preset", "test,tag", as_default=False, overwrite=True)
            assert success, f"ViewModel failed to save preset: {error}"

            app.post_message(ConfigChanged(is_full_refresh=True, source="test"))
            await app.ui_update_complete_event.wait()
            app.ui_update_complete_event.clear()

            preset_table = app.query_one("#preset_browser_table", DataTable)
            row_keys = [r.value for r in preset_table.rows.keys()]
            assert "my_test_preset" in row_keys

            expected_file_path = workspace_presets_dir / "snake" / "single" / "my_test_preset.yaml"
            assert expected_file_path.exists()
