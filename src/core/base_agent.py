# src/core/base_agent.py

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
from pydantic import BaseModel

from src.models.model_factory import ModelFactory

class BaseAgent(ABC):
    """
    Abstract Base Class for all learning agents.

    Implements the modern 'Agent' Protocol (act/update) by bridging
    calls to the legacy methods (choose_action/learn).
    """

    def __init__(self,
                 agent_config: BaseModel,
                 model_factory: ModelFactory):
        self.config = agent_config
        self.model_factory = model_factory
        self.model: Optional[Any] = None
        self.target_model: Optional[Any] = None

    # --- Protocol Implementation (Modern Interface) ---

    def act(self, obs: Any, explore: bool = True) -> Any:
        """Protocol compliant alias for choose_action."""
        return self.choose_action(obs, explore)

    def update(self, batch: Dict[str, Any]) -> Dict[str, float]:
        """Protocol compliant alias for learn."""
        return self.learn(batch)

    # --- Legacy Abstract Methods (To be deprecated eventually) ---

    @abstractmethod
    def choose_action(self, state_features: np.ndarray, explore: bool = True) -> Any:
        pass

    @abstractmethod
    def learn(self, batch: Dict[str, np.ndarray]) -> Dict[str, Any]:
        pass

    @abstractmethod
    def save_state(self, path_prefix_or_dir: str) -> List[str]:
        # Map Protocol 'save' to this if needed, or vice versa
        pass

    @abstractmethod
    def load_state(self, path_prefix_or_dir: str, agent_config_override: Optional[BaseModel] = None):
        pass

    # --- Protocol aliases for Save/Load ---
    def save(self, path: str) -> List[str]:
        return self.save_state(path)

    def load(self, path: str) -> None:
        self.load_state(path)

    @abstractmethod
    def get_hyperparameters(self) -> Dict[str, Any]:
        pass

    # --- Helper Methods ---

    def remember_experience(self, state: np.ndarray, action: Any, reward: float,
                            next_state: np.ndarray, done: bool,
                            raw_obs: Optional[Dict[str, Any]] = None,
                            next_raw_obs: Optional[Dict[str, Any]] = None
                           ) -> Optional[Union[Tuple, Dict]]:
        # Base pass-through
        return (state, action, reward, next_state, done)

    def get_trajectory(self) -> List:
        return []

    def update_target_networks(self, tau: Optional[float] = None):
        pass

    def reset_per_episode(self):
        pass

    def set_train_mode(self, training_and_exploring: bool):
        pass
