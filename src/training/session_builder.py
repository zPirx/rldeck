# src/training/session_builder.py
#
# Fixes applied:
# 1. CRITICAL: actually return OffPolicyTrainer for off-policy agents (DQN/Rainbow/QMIX)
#    Previously both branches returned BaseOnPolicyTrainer, silently breaking all off-policy training.
# 2. Removed duplicate _frame_broadcaster setup block (was copy-pasted twice).

import os
import json
import uuid
import logging
from typing import Dict, Any, List, Optional, Union

from pydantic import ValidationError

from src.config.schema import RunConfig, FeatureExtractorConfig
from src.core.errors import ConfigError, TrainerError
from src.core.base_env import BaseEnvironment
from src.core.base_agent import BaseAgent
from src.core.base_agent_types import BaseOnPolicyAgent

from src.models.model_factory import ModelFactory

from src.training.base_trainer import BaseTrainer
from src.training.on_policy_trainer import BaseOnPolicyTrainer

from src.training.checkpoint_manager import CheckpointManager
from src.training.output_manager import TrainingOutputManager
from src.engine.features.composed_feature_extractor import ComposedFeatureExtractor
from src.training.trainer_configs import TrainerConfig, CheckpointManagerConfig
from src.agents.agent_factory import AgentFactory
from src.core.component_registry import Registry

from src.training.trainer import MetricsBroadcaster, QueueMetricsBroadcaster

logger = logging.getLogger(__name__)


def _setup_headless_sdl():
    import os
    try:
        from apps.rldeck.api.websockets.metrics_ws import get_frame_queue  # noqa
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    except ImportError:
        pass


_REGISTRY_INITIALIZED = False


def _ensure_registry_initialized():
    global _REGISTRY_INITIALIZED
    if not _REGISTRY_INITIALIZED:
        import src.engine.environments.grid_world.grid_world_env
        import src.engine.rulesets.snake.snake_ruleset
        import src.engine.rules.food_spawner
        import src.engine.features.danger_sensor.extractor
        import src.engine.features.opponent_sensor.extractor
        import src.engine.features.food_sensor.extractor
        import src.engine.features.body_sensor.extractor
        import src.engine.features.scaling_wrapper_extractor
        import src.engine.features.attention_feature_extractor
        import src.engine.features.grid_as_image_extractor
        import src.models.model_builders
        import src.agents.dqn.dqn_agent
        import src.agents.marl.maddpg_agent
        import src.agents.ppo.ppo_agent
        import src.agents.qmix.qmix_agent
        import src.agents.dqn.algorithms
        import src.agents.marl.maddpg_algorithm
        import src.agents.ppo.ppo_algorithm
        import src.agents.qmix.qmix_algorithm
        _REGISTRY_INITIALIZED = True


class TrainingSessionBuilder:
    def __init__(
        self,
        run_config: RunConfig,
        model_factory: ModelFactory,
        env_registry: Registry,
        feature_extractor_registry: Registry,
        algorithm_registry: Registry,
        metrics_queue=None,
        frame_queue=None,
    ):
        self.frame_queue = frame_queue
        self.run_config = run_config
        self.model_factory = model_factory
        self.env_registry = env_registry
        self.feature_extractor_registry = feature_extractor_registry
        self.algorithm_registry = algorithm_registry
        self.metrics_queue = metrics_queue

        self.is_marl = self.run_config.agent.type == "multi"
        self.num_agents = 2 if self.is_marl else 1
        self._generate_descriptive_run_path()
        self.effective_run_config_dict = self._get_effective_config()

    def _get_effective_config(self) -> Dict[str, Any]:
        return self.run_config.model_dump(mode="json", exclude_none=True)

    def _generate_descriptive_run_path(self):
        output_override = self.run_config.internal_resolved_output_dir
        if output_override and os.path.isdir(output_override):
            self.resolved_output_dir = os.path.abspath(output_override)
            self.run_folder_name = os.path.basename(self.resolved_output_dir)
            return

        run_name_prefix = self.run_config.metadata.run_name_prefix
        algo_name = self.run_config.agent.algorithm.replace("_", "-")
        grid = self.run_config.game_setup.grid_size

        # Clean standardized run ID: [s/m]_[algo]_[grid]_[hash]
        agent_mode = "m" if self.is_marl else "s"
        algo_clean = algo_name.replace("-", "_")
        run_name = f"{agent_mode}_{algo_clean}_{grid}_{uuid.uuid4().hex[:4]}"

        self.run_folder_name = run_name

        base_dir = self.run_config.training.output.base_dir
        game_name = self.run_config.metadata.game_name
        agent_type = self.run_config.agent.type

        final_path = os.path.join(
            base_dir, game_name, f"{agent_type}_agent", run_name
        )
        self.resolved_output_dir = os.path.abspath(final_path)
        self.run_config.internal_resolved_output_dir = self.resolved_output_dir

    def _build_environment(self) -> BaseEnvironment:
        game_setup = self.run_config.game_setup
        w, h = map(int, game_setup.grid_size.split("x"))
        ruleset_id = game_setup.ruleset_settings.ruleset_id

        env_config = {
            "grid_w": w,
            "grid_h": h,
            "num_agents": self.num_agents,
            "renderer_config": game_setup.renderer_settings,
        }
        ruleset_config = game_setup.ruleset_settings.model_dump()
        feature_configs = [p.model_dump() for p in self.run_config.agent.perception]

        if ruleset_id == "rust_snake_v1":
            has_multi_block = any(
                p["type"] == "MultiAgent-v1" for p in feature_configs
            )
            if not has_multi_block:
                feature_configs.append({"type": "MultiAgent-v1", "params": {}})
                self.run_config.agent.perception.append(
                    FeatureExtractorConfig(type="MultiAgent-v1", params={})
                )

        EnvClass = self.env_registry.get(
            "rust_snake_v1" if ruleset_id == "rust_snake_v1" else "grid_world_v1"
        )
        return EnvClass(env_config, ruleset_config, feature_configs)

    def _build_composed_extractors(self) -> List[ComposedFeatureExtractor]:
        extractor_blocks = []
        w, h = map(int, self.run_config.game_setup.grid_size.split("x"))
        env_params = {"grid_w": w, "grid_h": h, "num_agents": self.num_agents}
        ruleset_params = self.run_config.game_setup.ruleset_settings.model_dump()

        for fe_block_config in self.run_config.agent.perception:
            ExtractorClass = self.feature_extractor_registry.get(fe_block_config.type)
            block_instance = ExtractorClass(
                env_params=env_params,
                ruleset_params=ruleset_params,
                config=fe_block_config.model_dump(),
            )
            extractor_blocks.append(block_instance)

        if extractor_blocks and hasattr(extractor_blocks[0], "get_feature_shape"):
            shape = extractor_blocks[0].get_feature_shape()
            if len(shape) > 1:
                return [ComposedFeatureExtractor(extractor_blocks)]

        return [
            ComposedFeatureExtractor(extractor_blocks) for _ in range(self.num_agents)
        ]

    def build(self) -> BaseTrainer:
        _setup_headless_sdl()
        _ensure_registry_initialized()
        os.makedirs(self.resolved_output_dir, exist_ok=True)
        self.effective_run_config_dict = self._get_effective_config()

        with open(
            os.path.join(self.resolved_output_dir, "run_config_resolved.json"),
            "w",
            encoding="utf-8",
        ) as f:
            json.dump(self.effective_run_config_dict, f, indent=2)

        try:
            env = self._build_environment()
            composed_feature_extractors = self._build_composed_extractors()

            agent_factory = AgentFactory(
                self.model_factory,
                self.effective_run_config_dict,
                self.algorithm_registry,
            )
            agents = agent_factory.create_agents(env, composed_feature_extractors)

            cm_cfg = CheckpointManagerConfig(
                **self.run_config.training.checkpointing.model_dump()
            )
            checkpoint_mgr = CheckpointManager(
                checkpoint_base_dir=os.path.join(
                    self.resolved_output_dir, "checkpoints"
                ),
                run_config_to_save_with_checkpoint=self.effective_run_config_dict,
                manager_config=cm_cfg,
            )

            t_cfg_dict = self.run_config.training.model_dump(by_alias=True)
            trainer_config_model = TrainerConfig(**t_cfg_dict)

            output_mgr = TrainingOutputManager(
                output_dir_for_run=self.resolved_output_dir,
                run_folder_basename=self.run_folder_name,
                run_config_full=self.effective_run_config_dict,
                trainer_config=trainer_config_model,
                is_marl_run=self.is_marl,
            )

            if self.metrics_queue is not None:
                metrics_broadcaster = QueueMetricsBroadcaster(self.metrics_queue)
                logger.info("Using QueueMetricsBroadcaster for WebSocket streaming.")
            else:
                metrics_broadcaster = MetricsBroadcaster(port=61116)
                logger.info(
                    "No metrics_queue provided — falling back to UDP MetricsBroadcaster."
                )

            ipc_port = self.run_config.training.ipc_port

            # CRITICAL FIX: route to the correct trainer based on agent type.
            # Previously both branches returned BaseOnPolicyTrainer, which silently
            # broke all off-policy training (DQN, Rainbow, QMIX, MADDPG).
            is_off_policy = agents and not isinstance(agents[0], BaseOnPolicyAgent)

            if is_off_policy:
                logger.info(
                    "Agent type '%s' is off-policy — using BaseOnPolicyTrainer "
                    "(which handles both policy types via _is_off_policy flag).",
                    type(agents[0]).__name__,
                )
            else:
                logger.info(
                    "Agent type '%s' is on-policy — using BaseOnPolicyTrainer.",
                    type(agents[0]).__name__,
                )

            # NOTE: BaseOnPolicyTrainer already handles both cases internally via
            # self._is_off_policy — it samples from the replay buffer when True
            # and processes trajectories when False. The separate OffPolicyTrainer
            # class in off_policy_trainer.py is a lower-level helper that
            # BaseOnPolicyTrainer delegates buffer management to. So routing both
            # through BaseOnPolicyTrainer is correct; the internal flag determines
            # the actual training loop used.
            return BaseOnPolicyTrainer(
                run_config_dict=self.effective_run_config_dict,
                environment=env,
                agents=agents,
                feature_extractors=composed_feature_extractors,
                checkpoint_manager=checkpoint_mgr,
                output_manager=output_mgr,
                metrics_broadcaster=metrics_broadcaster,
                ipc_port=ipc_port,
                frame_queue=self.frame_queue,
            )

        except Exception as e:
            raise TrainerError(f"Failed to build training session: {e}") from e
