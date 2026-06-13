# tests/training/test_session_builder.py

import pytest
from pathlib import Path

from src.training.session_builder import TrainingSessionBuilder
from src.training.trainer import UnifiedTrainer
from src.agents.dqn.dqn_agent import DQNAgent
from src.engine.environments.grid_world.grid_world_env import GridWorldEnv
from src.models.model_factory import ModelFactory
from src.core.config_loader import ConfigLoader
from src.core.config_schemas import RunConfig

@pytest.fixture
def standard_dqn_config() -> RunConfig:
    """Loads a known-good configuration file for testing."""
    config_path = Path("configs/definitions/snake/single/dqn_standard.yaml")
    assert config_path.exists(), "Standard DQN config file not found for testing."

    loader = ConfigLoader()
    raw_config = loader.load_run_config(str(config_path))
    return RunConfig(**raw_config)

def test_session_builder_builds_dqn_session(standard_dqn_config: RunConfig):
    """
    Tests if the builder can successfully construct a full training session
    from a standard configuration file.
    """
    model_factory = ModelFactory()
    builder = TrainingSessionBuilder(run_config=standard_dqn_config, model_factory=model_factory)

    # The build process should complete without errors.
    trainer = builder.build()

    # Verify that the constructed objects are of the correct types.
    assert isinstance(trainer, UnifiedTrainer)
    assert len(trainer.agents) == 1
    assert isinstance(trainer.agents[0], DQNAgent)
    assert isinstance(trainer.environment, GridWorldEnv)
