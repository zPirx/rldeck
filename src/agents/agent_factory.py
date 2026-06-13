# src/agents/agent_factory.py
from typing import List, Dict, Any

from src.core.base_agent import BaseAgent
from src.core.base_env import BaseEnvironment
from src.engine.features.composed_feature_extractor import ComposedFeatureExtractor
from src.models.model_factory import ModelFactory
from src.core.component_registry import Registry
from src.core.errors import ConfigError

class AgentFactory:
    """A factory for creating agent instances from configuration."""

    def __init__(self, model_factory: ModelFactory, full_run_config_dict: Dict[str, Any], algorithm_registry: Registry):
        self.model_factory = model_factory
        self.full_run_config_dict = full_run_config_dict
        self.algorithm_registry = algorithm_registry

    def create_agents(self, env: BaseEnvironment, extractors: List[ComposedFeatureExtractor]) -> List[BaseAgent]:
        """Creates a list of agents based on the run configuration."""
        agent_config = self.full_run_config_dict.get("agent", {})
        is_marl = agent_config.get("type") == "multi"

        if is_marl:
            return [self._create_marl_team(env, extractors)]
        else:
            return [self._create_single_agent(env, extractors[0], env)]

    def _create_single_agent(self, env: BaseEnvironment, extractor: ComposedFeatureExtractor, environment_ref: BaseEnvironment) -> BaseAgent:
        agent_config_dict = self.full_run_config_dict.get("agent", {})
        algorithm_name = agent_config_dict.get("algorithm")

        if not algorithm_name:
            raise ConfigError("Agent configuration is missing 'algorithm'.")

        AlgorithmModule = self.algorithm_registry.get(algorithm_name)

        AgentClass = AlgorithmModule.get_agent_class()
        algo_instance = AlgorithmModule()
        AlgoConfigSchema = algo_instance.get_config_schema()

        model_arch_id_key = agent_config_dict.get("network")
        if not model_arch_id_key:
            raise ConfigError("Agent configuration is missing 'network'.")

        networks = self.full_run_config_dict.get("networks", {})
        model_arch_params = networks.get(model_arch_id_key)

        if not model_arch_params:
            raise ConfigError(f"Model architecture '{model_arch_id_key}' not found in 'networks' block.")

        # noisy_layers lives in agent.hyperparameters after V3 migration
        is_model_noisy = int(agent_config_dict.get("hyperparameters", {}).get("noisy_layers", 0)) > 0

        full_hyperparams = {
            **agent_config_dict.get("hyperparameters", {}),
            'algorithm_name': algorithm_name,
            'network': model_arch_id_key,
        }

        agent_cfg_pydantic = AlgoConfigSchema(**full_hyperparams)

        agent_args = {
            "agent_config": agent_cfg_pydantic,
            "config": agent_cfg_pydantic.model_dump() if hasattr(agent_cfg_pydantic, "model_dump") else vars(agent_cfg_pydantic),
            "state_shape": extractor.get_feature_shape(),
            "action_size": env.action_space.n,
            "model_factory": self.model_factory,
            "full_run_config_dict": self.full_run_config_dict,
        }

        if algorithm_name in["ddqn_per", "rainbow"]:
            agent_args["model_output_spec"] = algo_instance.get_model_output_spec(agent_cfg_pydantic)
            strategy_args = algo_instance.create_strategies(agent_cfg_pydantic, is_model_noisy=is_model_noisy)
            agent_args.update(strategy_args)
            agent_args["feature_extractors"] = extractor.blocks

        elif algorithm_name == "ppo":
            strategy_args = algo_instance.create_strategies(agent_cfg_pydantic)
            agent_args.update(strategy_args)
            agent_args["environment_ref"] = environment_ref

        return AgentClass(**agent_args)

    def _create_marl_team(self, env: BaseEnvironment, extractors: List[ComposedFeatureExtractor]) -> BaseAgent:
        agent_config_dict = self.full_run_config_dict.get("agent", {})
        algorithm_name = agent_config_dict.get("algorithm")

        if not algorithm_name:
            raise ConfigError("Multi-agent configuration is missing 'algorithm'.")

        AlgorithmModule = self.algorithm_registry.get(algorithm_name)
        AgentClass = AlgorithmModule.get_agent_class()
        algo_instance = AlgorithmModule()
        AlgoConfigSchema = algo_instance.get_config_schema()

        full_hyperparams = {
            **agent_config_dict.get("hyperparameters", {}),
            'algorithm_name': algorithm_name,
        }
        agent_cfg_pydantic = AlgoConfigSchema(**full_hyperparams)

        local_shape = extractors[0].get_feature_shape()
        global_shape = (local_shape[0] * len(extractors),)

        agent_args = {
            "agent_config": agent_cfg_pydantic,
            "config": agent_cfg_pydantic.model_dump() if hasattr(agent_cfg_pydantic, "model_dump") else vars(agent_cfg_pydantic),
            "local_state_shape": local_shape,
            "global_state_shape": global_shape,
            "action_size": env.action_space.spaces[0].n,
            "num_agents_in_team": len(extractors),
            "model_factory": self.model_factory,
            "full_run_config_dict": self.full_run_config_dict,
        }

        return AgentClass(**agent_args)
