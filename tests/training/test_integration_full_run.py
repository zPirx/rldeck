# tests/training/test_integration_full_run.py

import pytest
from pathlib import Path

from src.core.config_loader import ConfigLoader
from src.core.config_schemas import RunConfig
from src.models.model_factory import ModelFactory
from src.training.session_builder import TrainingSessionBuilder
from src.training.trainer import UnifiedTrainer

# Mark all tests in this file as belonging to the 'core' suite and being 'slow'.
pytestmark = [pytest.mark.core, pytest.mark.slow]

def test_training_pipeline_completes(tmp_path: Path):
    """
    Tests the full training pipeline from config loading to completion.
    Uses the tmp_path fixture to ensure all artifacts are created in a
    temporary directory that is automatically cleaned up.
    """
    # 1. Load the minimal test configuration
    config_path = Path("tests/fixtures/configs/minimal_dqn_run.yaml")
    assert config_path.exists(), "Minimal DQN test config file not found."

    loader = ConfigLoader()
    raw_config = loader.load_run_config(str(config_path))

    # 2. **Crucially, override the output directory to use the temp path**
    # This ensures no files are left behind after the test.
    raw_config["output_base_dir_override"] = str(tmp_path)

    pydantic_config = RunConfig(**raw_config)
    
    # 3. Build the full training session
    model_factory = ModelFactory()
    builder = TrainingSessionBuilder(run_config=pydantic_config, model_factory=model_factory)
    trainer = builder.build()

    assert isinstance(trainer, UnifiedTrainer)
    
    # 4. Run the training
    trainer.train()

    # 5. Assert the results
    # Check that the trainer completed the correct number of episodes
    assert trainer.metrics_manager.all_episode_summaries[-1]["episode_num_trainer"] == 2
    
    # Check that output files were created in the temporary directory
    output_dir = Path(trainer.output_manager.output_dir)
    assert (output_dir / "summary_final.json").exists()
    assert (output_dir / "checkpoints").is_dir()
    assert (output_dir / "run_config_resolved.json").exists()
