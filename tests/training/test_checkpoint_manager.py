# tests/training/test_checkpoint_manager.py

import pytest
from pathlib import Path
import os
import json

from src.training.trainer import UnifiedTrainer
from src.training.session_builder import TrainingSessionBuilder
from src.core.config_loader import ConfigLoader
from src.core.config_schemas import RunConfig
from src.models.model_factory import ModelFactory
from src.core.errors import CheckpointError

pytestmark = [pytest.mark.core, pytest.mark.slow]

@pytest.fixture
def trainer_for_checkpoint_test(tmp_path: Path) -> UnifiedTrainer:
    """Provides a configured trainer instance ready for a short run."""
    config_path = Path("tests/fixtures/configs/minimal_dqn_run.yaml")
    loader = ConfigLoader()
    raw_config = loader.load_run_config(str(config_path))

    raw_config["training"]["num_episodes"] = 5
    raw_config["output_base_dir_override"] = str(tmp_path)

    pydantic_config = RunConfig(**raw_config)

    model_factory = ModelFactory()
    builder = TrainingSessionBuilder(run_config=pydantic_config, model_factory=model_factory)
    return builder.build()

def test_resume_from_checkpoint(trainer_for_checkpoint_test: UnifiedTrainer, tmp_path: Path):
    """
    Tests the critical workflow of running, checkpointing, and resuming a training session.
    """
    # --- Phase 1: Initial Run ---
    trainer1 = trainer_for_checkpoint_test
    trainer1.train()

    assert trainer1.current_episode_num == 5
    assert trainer1.total_env_steps > 0

    # --- FIX: Use the actual output directory from the trainer ---
    run_dir_path = Path(trainer1.output_manager.output_dir)
    assert run_dir_path.is_dir()

    final_checkpoint_path = run_dir_path / "checkpoints" / "chkpt_ep000005_final"

    assert final_checkpoint_path.is_dir(), "Final checkpoint was not created."
    assert (final_checkpoint_path / "trainer_metadata.json").exists()
    assert (final_checkpoint_path / "replay_buffer.npz").exists()

    # --- Phase 2: Resume Run ---

    config_path = Path("tests/fixtures/configs/minimal_dqn_run.yaml")
    loader = ConfigLoader()
    raw_config_resume = loader.load_run_config(str(config_path))

    raw_config_resume["training"]["num_episodes"] = 10

    # --- FIX: Crucially, force the new builder to use the SAME output directory ---
    raw_config_resume["output_base_dir_override"] = str(run_dir_path)

    pydantic_config_resume = RunConfig(**raw_config_resume)

    builder2 = TrainingSessionBuilder(run_config=pydantic_config_resume, model_factory=ModelFactory())
    trainer2 = builder2.build()

    resume_data = trainer2.checkpoint_manager.load_checkpoint(str(final_checkpoint_path))
    assert resume_data is not None

    trainer2.train(resume_checkpoint_data=resume_data)

    # --- Phase 3: Assertions ---
    assert trainer2.current_episode_num == 10
    assert trainer2.total_env_steps > trainer1.total_env_steps
    assert len(trainer2.replay_buffer) > 0
    assert len(trainer2.replay_buffer) >= len(trainer1.replay_buffer)

    # --- FIX: Check for the new checkpoint in the correct, shared directory ---
    final_checkpoint_path_resumed = run_dir_path / "checkpoints" / "chkpt_ep000010_final"
    assert final_checkpoint_path_resumed.is_dir()
