# src/core/base_algorithm.py
from abc import ABC, abstractmethod
from typing import Dict, Type, Any
from pydantic import BaseModel

# Forward declaration to avoid circular import
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from src.core.base_agent import BaseAgent

class Strategy(ABC):
    """A marker interface for strategy objects."""
    pass

class BaseAlgorithm(ABC):
    """
    Defines the contract for a self-contained algorithm, encapsulating its
    name, configuration schema, and strategy creation logic.
    """

    @staticmethod
    @abstractmethod
    def get_name() -> str:
        """Returns the unique string identifier for the algorithm."""
        pass

    @staticmethod
    @abstractmethod
    def get_config_schema() -> Type[BaseModel]:
        """Returns the Pydantic model for this algorithm's hyperparameters."""
        pass

    @staticmethod
    @abstractmethod
    def get_agent_class() -> Type['BaseAgent']:
        """Returns the agent class that this algorithm is designed for."""
        pass

    @abstractmethod
    def create_strategies(self, config: BaseModel, **kwargs) -> Dict[str, Strategy]:
        """Instantiates and returns a dictionary of strategy objects."""
        pass

    @abstractmethod
    def get_model_output_spec(self, config: BaseModel) -> Dict[str, Any]:
        """Returns a dictionary specifying the required model output structure."""
        pass
