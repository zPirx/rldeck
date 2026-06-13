# apps/tui/main.py
import os
import sys
import pathlib
import argparse
import logging
import contextlib # NEW: For redirecting stderr

from src.core.config_schemas import RunConfig
import src.training.trainer_configs
import src.core.config_schemas
from src.utils.tf_utils import initialize_tensorflow

# Centralized imports to populate component registries for the TUI at startup.
import src.engine.environments.grid_world.grid_world_env
import src.engine.rulesets.snake.snake_ruleset
import src.engine.rules.food_spawner

import src.engine.features.danger_sensor.extractor
import src.engine.features.opponent_sensor.extractor
import src.engine.features.food_sensor.extractor
import src.engine.features.body_sensor.extractor
import src.engine.features.grid_as_image_extractor
import src.engine.features.scaling_wrapper_extractor
import src.engine.features.attention_feature_extractor

import src.models.model_builders

import src.agents.dqn.algorithms
import src.agents.ppo.ppo_algorithm
import src.agents.qmix.qmix_algorithm

import src.agents.dqn.dqn_agent
import src.agents.marl.maddpg_agent
import src.agents.ppo.ppo_agent
import src.agents.qmix.qmix_agent

from apps.tui.app import TrainingApp
from src.utils.workspace_manager import ensure_default_configs_exist
from apps.tui.logging_handler import TuiLogHandler

SAFETY_FILE_CHECK = "pyproject.toml"

def main():
    """Main entry point for the TUI application."""
    if not pathlib.Path(SAFETY_FILE_CHECK).exists():
        if not os.path.exists(SAFETY_FILE_CHECK):
            logging.basicConfig(level=logging.CRITICAL)
            logging.critical(f"Safety check failed. Must be run from project root.")
            return

    ensure_default_configs_exist()

    # Manually resolve the forward reference for Pydantic before use.
    src.core.config_schemas.TrainingConfig = src.training.trainer_configs.TrainerConfig
    RunConfig.model_rebuild()

    # Initialize TensorFlow settings (memory growth, etc.)
    initialize_tensorflow()

    # --- CRITICAL FIX: Silent GPU Warmup ---
    # Force TF to initialize the GPU now, capturing all the C++ startup logs (I0000...)
    # so they print to /dev/null instead of over the TUI interface later.
    try:
        import tensorflow as tf
        # We redirect file descriptors 1 (stdout) and 2 (stderr) at the OS level
        # This catches C++ logs that bypass sys.stderr
        with open(os.devnull, "w") as fnull:
            with contextlib.redirect_stderr(fnull), contextlib.redirect_stdout(fnull):
                # Triggering list_physical_devices or creating a tensor usually wakes up the runtime
                _ = tf.config.list_physical_devices('GPU')
                _ = tf.zeros([1])
    except Exception:
        pass # If TF fails here, the app handles it later/gracefully
    # ---------------------------------------

    parser = argparse.ArgumentParser(description="Grid World V1 TUI")
    parser.add_argument(
        "--game",
        type=str,
        choices=['snake'],
        help="Pre-select a game to load directly."
    )
    args = parser.parse_args()

    app = TrainingApp(game_to_load=args.game)

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(TuiLogHandler(app))
    root_logger.setLevel(logging.INFO)
    logging.getLogger("textual").setLevel(logging.WARNING)

    app.run()

if __name__ == "__main__":
    main()
