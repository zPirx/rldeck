# apps/cli/main.py
import logging
import sys

import os
import sys
# Warn about Conda Tkinter font rendering issues
if "CONDA_PREFIX" in os.environ and sys.platform.startswith("linux"):
    print("[SYSTEM WARNING] Running inside a Conda environment on Linux.")
    print("                 If UI fonts render poorly (un-aliased/bitmap), execute:")
    print("                 conda install -c conda-forge tk=*=xft_*")

from pathlib import Path
import json
import argparse
from typing import Dict, Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config.manager import ConfigManager
from src.config.schema import RunConfig
from src.core.errors import TrainerError, CheckpointError, AgentLoaderError, ConfigError
from src.models.model_factory import ModelFactory
from src.training.session_builder import TrainingSessionBuilder
from src.utils.tf_utils import initialize_tensorflow
from src.utils.general_utils import ensure_reproducibility, send_ipc_message
from src.core.component_registry import ENV_REGISTRY, FEATURE_EXTRACTOR_REGISTRY, ALGORITHM_REGISTRY

def handle_train_mode(cli_args: argparse.Namespace, run_config: RunConfig):
    startup_message = {"type": "status_update", "payload": {"status": "started", "message": "Training process initialized."}}
    send_ipc_message(startup_message)

    if cli_args.output_dir:
        run_config.training.output.base_dir = cli_args.output_dir
    if cli_args.num_episodes is not None:
        run_config.training.num_episodes = cli_args.num_episodes
    if cli_args.seed is not None:
        run_config.metadata.random_seed = cli_args.seed

    if cli_args.device is not None:
        run_config.training.device = cli_args.device
    if cli_args.mixed_precision:
        run_config.training.mixed_precision = True

    if run_config.metadata.random_seed is not None:
        ensure_reproducibility(run_config.metadata.random_seed)

    initialize_tensorflow(run_config.training.device, run_config.training.mixed_precision)

    builder = TrainingSessionBuilder(
        run_config=run_config,
        model_factory=ModelFactory(),
        env_registry=ENV_REGISTRY,
        feature_extractor_registry=FEATURE_EXTRACTOR_REGISTRY,
        algorithm_registry=ALGORITHM_REGISTRY
    )

    # CRITICAL FIX: Broadcast the resolved output directory and run name immediately
    send_ipc_message({
        "type": "status_update",
        "payload": {
            "status": "directory_ready",
            "message": "Output directory resolved.",
            "run_output_dir": builder.resolved_output_dir
        }
    })
    send_ipc_message({"type": "run_name_update", "payload": {"run_name": builder.run_folder_name}})

    trainer = builder.build()

    resume_data = None
    if cli_args.resume_from_checkpoint:
        try:
            resume_data = trainer.checkpoint_manager.load_checkpoint(cli_args.resume_from_checkpoint)
        except CheckpointError as e:
            raise TrainerError(f"Failed to load checkpoint: {e}") from e

    trainer.train(resume_checkpoint_data=resume_data)

def main():
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - [%(module)s.%(funcName)s:%(lineno)d] - %(message)s',
        stream=sys.stderr
    )

    parser = argparse.ArgumentParser(description="Grid World V1 CLI.", formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    subparsers = parser.add_subparsers(dest="mode", title="Modes", required=True)

    train_p = subparsers.add_parser("train", help="Run a training session.")
    train_p.set_defaults(func=handle_train_mode)
    train_p.add_argument("--config", type=str, help="Path to a full configuration YAML file.")
    train_p.add_argument("--preset", type=str, help="Name of a preset/definition to load (e.g., snake/single/dqn_base).")
    train_p.add_argument("--output_dir", type=str, help="Override the output base directory.")
    train_p.add_argument("--num_episodes", type=int, help="Override number of episodes.")
    train_p.add_argument("--device", type=str, choices=["auto", "cpu", "gpu"], help="Compute device.")
    train_p.add_argument("--seed", type=int, help="Override random seed.")
    train_p.add_argument("--resume_from_checkpoint", type=str, help="Path to checkpoint directory to resume.")
    train_p.add_argument("--mixed-precision", action='store_true', help="Enable mixed precision.")

    args = parser.parse_args()

    try:
        config_manager = ConfigManager()
        run_config = None

        if hasattr(args, 'config') and args.config:
            run_config = config_manager.load_config(args.config)
        elif hasattr(args, 'preset') and args.preset:
            run_config = config_manager.load_config(args.preset)

        if not run_config and args.mode == 'train':
            raise ConfigError("Training mode requires either --config or --preset.")

        if hasattr(args, 'func'):
            args.func(args, run_config)

    except (ConfigError, TrainerError, CheckpointError) as e:
        logging.critical(f"Application Error: {e}", exc_info=True)
        sys.exit(1)
    except Exception as e:
        logging.critical(f"Unhandled Exception: {e}", exc_info=True)
        sys.exit(99)
    finally:
        # Note: passing run_output_dir here is hard because main() doesn't know it directly.
        # We rely on handle_train_mode sending it earlier via "directory_ready".
        shutdown_message = {"type": "status_update", "payload": {"status": "finished", "message": "Training script finished."}}
        send_ipc_message(shutdown_message)

if __name__ == "__main__":
    main()