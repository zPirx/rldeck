from typing import Type, Dict, Any
from pydantic import BaseModel

from src.core.base_algorithm import BaseAlgorithm, Strategy
from src.core.base_agent import BaseAgent
from src.agents.marl.maddpg_agent import MADDPGAgent
from src.core.component_registry import ALGORITHM_REGISTRY
from src.agents.marl.marl_agent_config import MARLAgentConfig

class MADDPGAlgorithm(BaseAlgorithm):
    """Encapsulates the registration and configuration for the MADDPG algorithm."""
    @staticmethod
    def get_name() -> str:
        return "maddpg"

    @staticmethod
    def get_config_schema() -> Type[BaseModel]:
        return MARLAgentConfig

    @staticmethod
    def get_agent_class() -> Type[BaseAgent]:
        return MADDPGAgent

    def create_strategies(self, config: MARLAgentConfig, **kwargs) -> Dict[str, Strategy]:
        return {}

    def get_model_output_spec(self, config: MARLAgentConfig) -> Dict[str, Any]:
        return {}

ALGORITHM_REGISTRY.register(MADDPGAlgorithm.get_name(), MADDPGAlgorithm)
