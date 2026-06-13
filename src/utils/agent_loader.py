# src/utils/agent_loader.py
import os
import json
import logging
from typing import Tuple, Dict, Any, List

from src.core.base_agent import BaseAgent
from src.config.manager import ConfigManager  # NEW
from src.config.schema import RunConfig       # NEW
from src.models.model_factory import ModelFactory
from src.core.errors import AgentLoaderError, ConfigError
from src.engine.features.composed_feature_extractor import ComposedFeatureExtractor
from src.agents.agent_factory import AgentFactory
from src.core.component_registry import Registry

logger = logging.getLogger(__name__)

def _build_feature_extractors(run_config: RunConfig, feature_extractor_registry: Registry) -> List[ComposedFeatureExtractor]:
    w, h = map(int, run_config.game_setup.grid_size.split('x'))
    num_agents = 2 if run_config.agent.type == 'multi' else 1
    env_params = {"grid_w": w, "grid_h": h, "num_agents": num_agents}
    ruleset_params = run_config.game_setup.ruleset_settings.model_dump()

    extractor_blocks = []
    for fe_block_config in run_config.agent.perception:
        ExtractorClass = feature_extractor_registry.get(fe_block_config.type)
        block_instance = ExtractorClass(
            env_params=env_params,
            ruleset_params=ruleset_params,
            config=fe_block_config.model_dump()
        )
        extractor_blocks.append(block_instance)

    if extractor_blocks and hasattr(extractor_blocks[0], 'get_feature_shape'):
        shape = extractor_blocks[0].get_feature_shape()
        if len(shape) > 1:
             return [ComposedFeatureExtractor(extractor_blocks)]

    return [ComposedFeatureExtractor(extractor_blocks) for _ in range(num_agents)]

def load_agent_package(
    checkpoint_dir_path: str,
    model_factory: ModelFactory,
    env_registry: Registry,
    feature_extractor_registry: Registry,
    algorithm_registry: Registry
) -> Tuple[List[BaseAgent], List[ComposedFeatureExtractor], Dict[str, Any]]:

    if not os.path.isdir(checkpoint_dir_path):
        raise AgentLoaderError(f"Checkpoint directory not found: {checkpoint_dir_path}")

    # Find config
    run_config_path = os.path.join(checkpoint_dir_path, "run_config_resolved.json")
    if not os.path.exists(run_config_path):
        # Try parent dir (usually the 'checkpoints' folder)
        parent_dir = os.path.dirname(checkpoint_dir_path)
        run_config_path = os.path.join(parent_dir, "run_config_resolved.json")
        if not os.path.exists(run_config_path):
             # Try grandparent dir (the actual run root folder)
             grandparent_dir = os.path.dirname(parent_dir)
             run_config_path = os.path.join(grandparent_dir, "run_config_resolved.json")
             if not os.path.exists(run_config_path):
                 raise AgentLoaderError(f"Could not find 'run_config_resolved.json' near {checkpoint_dir_path}")

    try:
        # Use ConfigManager to load even legacy configs, validating them against new Schema
        manager = ConfigManager()
        run_config = manager.load_config(run_config_path)

        feature_extractors = _build_feature_extractors(run_config, feature_extractor_registry)
        env_params = feature_extractors[0].env_params

        env_config_dict = {
            "grid_w": env_params["grid_w"],
            "grid_h": env_params["grid_h"],
            "num_agents": env_params["num_agents"],
            "renderer_config": run_config.game_setup.renderer_settings
        }
        ruleset_config_dict = run_config.game_setup.ruleset_settings.model_dump()
        feature_configs_list = [p.model_dump() for p in run_config.agent.perception]

        ruleset_id = ruleset_config_dict.get("ruleset_id", "")
        if ruleset_id == "rust_snake_v1":
            EnvClass = env_registry.get("rust_snake_v1")
        else:
            EnvClass = env_registry.get("grid_world_v1")
        full_env = EnvClass(env_config_dict, ruleset_config_dict, feature_configs_list)

        # Factory expects a dict
        config_dict = run_config.model_dump(mode='json')
        agent_factory = AgentFactory(model_factory, config_dict, algorithm_registry)
        agents = agent_factory.create_agents(full_env, feature_extractors)

        if not agents:
            raise AgentLoaderError("Agent factory failed to create any agents.")

        # Load Weights
        if run_config.agent.type == 'single':
            weights_prefix = os.path.join(checkpoint_dir_path, "agent_0")
            agents[0].load_state(weights_prefix)
        else:
            # MARL agents often handle loading their own sub-agent weights given a dir
            agents[0].load_state(checkpoint_dir_path)

        for agent in agents:
            agent.set_train_mode(False)

        full_env.close()
        return agents, feature_extractors, env_params

    except Exception as e:
        raise AgentLoaderError(f"Failed to load agent package: {e}") from e
