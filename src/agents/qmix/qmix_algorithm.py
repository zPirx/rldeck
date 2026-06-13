# src/agents/qmix/qmix_algorithm.py
from typing import Type, Dict, Any
from pydantic import BaseModel

from src.core.base_algorithm import BaseAlgorithm, Strategy
from src.core.base_agent import BaseAgent
from src.agents.qmix.qmix_agent import QMIXAgent
from src.core.component_registry import ALGORITHM_REGISTRY
from src.agents.qmix.qmix_config import QMIXConfig

class QMIXAlgorithm(BaseAlgorithm):
    """Encapsulates the registration and configuration for the QMIX algorithm."""
    @staticmethod
    def get_name() -> str:
        return "qmix"

    @staticmethod
    def get_config_schema() -> Type[BaseModel]:
        return QMIXConfig

    @staticmethod
    def get_agent_class() -> Type[BaseAgent]:
        """Returns the agent class this algorithm is designed for."""
        return QMIXAgent

    def create_strategies(self, config: QMIXConfig, **kwargs) -> Dict[str, Strategy]:
        return {}

    def get_model_output_spec(self, config: QMIXConfig) -> Dict[str, Any]:
        return {}

ALGORITHM_REGISTRY.register(QMIXAlgorithm.get_name(), QMIXAlgorithm)
