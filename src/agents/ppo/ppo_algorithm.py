# src/agents/ppo/ppo_algorithm.py
from typing import Type, Dict, Any
from pydantic import BaseModel

from src.core.base_algorithm import BaseAlgorithm, Strategy
from src.core.base_agent import BaseAgent
from src.core.component_registry import ALGORITHM_REGISTRY
from src.agents.ppo.ppo_agent import PPOAgent
from src.agents.ppo.ppo_config import PPOAgentConfig
from src.agents.ppo.strategies.ppo_strategies import AdvantageCalculationStrategy, PPOLossStrategy

class PPOAlgorithm(BaseAlgorithm):
    """Encapsulates the registration and configuration for the PPO algorithm."""
    @staticmethod
    def get_name() -> str:
        return "ppo"

    @staticmethod
    def get_config_schema() -> Type[BaseModel]:
        return PPOAgentConfig

    @staticmethod
    def get_agent_class() -> Type[BaseAgent]:
        """Returns the agent class this algorithm is designed for."""
        return PPOAgent

    def create_strategies(self, config: PPOAgentConfig, **kwargs) -> Dict[str, Strategy]:
        advantage_strategy = AdvantageCalculationStrategy(config=config)
        loss_strategy = PPOLossStrategy(config=config)

        return {
            "advantage_strategy": advantage_strategy,
            "loss_strategy": loss_strategy
        }

    def get_model_output_spec(self, config: PPOAgentConfig) -> Dict[str, Any]:
        return {}

ALGORITHM_REGISTRY.register(PPOAlgorithm.get_name(), PPOAlgorithm)
