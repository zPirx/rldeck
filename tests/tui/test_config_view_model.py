# tests/tui/test_config_view_model.py

import pytest
from pathlib import Path
from unittest.mock import MagicMock

from apps.tui.ui.view_models import ConfigViewModel
from src.models.model_factory import ModelFactory
from src.core.errors import ConfigError

@pytest.fixture
def loaded_view_model() -> ConfigViewModel:
    """Provides a ConfigViewModel instance loaded with a known preset for testing."""
    # This fixture ensures each test starts with a fresh, clean ViewModel.
    # We provide a MagicMock for the app_bus, as its functionality (posting messages)
    # is not the focus of these specific unit tests.
    mock_app_bus = MagicMock()
    vm = ConfigViewModel(model_factory=ModelFactory(), app_bus=mock_app_bus)

    # We use the same minimal config as the integration test for consistency.
    preset_path = Path("tests/fixtures/configs/minimal_dqn_run.yaml")
    success, error_msg = vm.load_config_from_path(str(preset_path), is_preset_load=True, preset_name="minimal_dqn")

    assert success, f"Fixture failed to load preset: {error_msg}"
    return vm

def test_update_parameter(loaded_view_model: ConfigViewModel):
    """Tests that updating a parameter works and correctly tracks the dirty state."""
    vm = loaded_view_model

    # Pre-condition: The model is not dirty initially.
    assert not vm.is_dirty
    assert "training.num_episodes" not in vm.changed_paths

    # Action: Update a parameter.
    success = vm.update_parameter("training.num_episodes", 500)
    assert success

    # Post-condition: The model is now dirty and the change is tracked.
    assert vm.is_dirty
    assert vm.get_parameter("training.num_episodes") == 500
    assert "training.num_episodes" in vm.changed_paths

def test_undo_last_change(loaded_view_model: ConfigViewModel):
    """Tests that undoing a change reverts the state correctly."""
    vm = loaded_view_model

    original_value = vm.get_parameter("training.num_episodes")
    vm.update_parameter("training.num_episodes", 999)
    assert vm.get_parameter("training.num_episodes") == 999
    assert vm.is_dirty

    # Action: Undo the change.
    undone_path = vm.undo_last_change()

    # Post-condition: The value is reverted and the model is clean again.
    assert undone_path == "training.num_episodes"
    assert vm.get_parameter("training.num_episodes") == original_value
    assert not vm.is_dirty
    assert "training.num_episodes" not in vm.changed_paths

def test_reset_parameter_to_original(loaded_view_model: ConfigViewModel):
    """Tests that resetting a parameter correctly cleans the dirty state for that path."""
    vm = loaded_view_model

    original_value = vm.get_parameter("training.batch_size")
    vm.update_parameter("training.batch_size", 999)
    assert vm.is_dirty and "training.batch_size" in vm.changed_paths

    # Action: Reset the parameter to its original value.
    vm.reset_parameter_to_original("training.batch_size")

    # Post-condition: The parameter is back to its original value and is no longer tracked as changed.
    assert not vm.is_dirty
    assert "training.batch_size" not in vm.changed_paths
    assert vm.get_parameter("training.batch_size") == original_value

def test_check_continuation_mode(loaded_view_model: ConfigViewModel):
    """Tests the logic for determining if a run can be resumed or must be fine-tuned."""
    vm = loaded_view_model

    # Set up the view model as if it were continuing from a run.
    vm.base_run_id_for_continuation = "test_run_123"

    # 1. No changes made -> Should be "resume"
    assert vm.check_continuation_mode() == "resume"

    # 2. Change a "resume-safe" hyperparameter -> Should still be "resume"
    vm.update_parameter("agent.hyperparameters.learning_rate", 0.999)
    assert vm.check_continuation_mode() == "resume"

    # 3. Change another "resume-safe" parameter
    vm.update_parameter("training.num_episodes", 5000)
    assert vm.check_continuation_mode() == "resume"

    # 4. Change an "unsafe" parameter (part of the model architecture) -> Must be "finetune"
    vm.update_parameter("agent.model.body_layers.0.units", 999)
    assert vm.check_continuation_mode() == "finetune"

    # 5. Undo the unsafe change -> Should go back to "resume"
    vm.undo_last_change()
    assert vm.check_continuation_mode() == "resume"

    # 6. Change a different "unsafe" parameter (replay buffer type) -> Must be "finetune"
    vm.update_parameter("training.replay_buffer.type", "uniform")
    assert vm.check_continuation_mode() == "finetune"
