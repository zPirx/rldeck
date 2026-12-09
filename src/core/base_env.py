# src/core/base_env.py
# === File: src/core/base_env.py ===

from abc import ABC, abstractmethod
import sys
from typing import Any, Tuple, Dict, Optional, List, Union

import numpy as np

class BaseEnvironment(ABC):
    """
    Abstract Base Class for all game environments in the SnakeAI framework.
    """

    def __init__(self, env_config: Dict[str, Any]):
        """
        Initializes the environment with a given configuration.
        """
        self.config: Dict[str, Any] = env_config

    @property
    @abstractmethod
    def action_space(self) -> Any:
        """
        The action space of the environment.
        """
        pass

    @property
    @abstractmethod
    def observation_space(self) -> Any:
        """
        The observation space of the environment.
        """
        pass

    @property
    @abstractmethod
    def num_agents(self) -> int:
        """The number of agents interacting with this environment."""
        pass

    @abstractmethod
    def reset(self, seed: Optional[int] = None, options: Optional[Dict[str, Any]] = None) -> Tuple[Union[Any, List[Any]], Dict[str, Any]]:
        """
        Resets the environment to its initial state.
        """
        pass

    @abstractmethod
    def step(self, action: Union[Any, List[Any]]) -> Tuple[Union[Any, List[Any]], Union[float, List[float]], Union[bool, Dict[Any, bool]], Union[bool, Dict[Any, bool]], Dict[str, Any]]:
        """
        Executes one time step within the environment.
        """
        pass

    @abstractmethod
    def render(self, mode: str = 'human', **kwargs) -> Optional[np.ndarray]:
        """
        Renders the environment.
        """
        pass

    @abstractmethod
    def close(self):
        """Performs any necessary cleanup for the environment (e.g., closing renderers)."""
        pass

    def get_global_state(self, raw_obs_package: Optional[List[Dict[str, Any]]] = None) -> Optional[np.ndarray]:
        """
        Returns a global state representation, if applicable (e.g., for MARL).
        """
        return None

    def get_potential(self, agent_idx: int, raw_observation: Dict[str, Any]) -> float:
        """
        Returns the potential function value P(s) for a state s and agent.
        This is used for Potential-Based Reward Shaping (PBRS)

        Environments that support PBRS (like Snake) should override this.
        """
        return 0.0

    def get_current_reward_structure(self) -> Dict[str, Any]:
        """
        Returns the current reward parameters of the environment.
        Useful for adaptive reward management.
        """
        return self.config

    def update_rewards(self, **kwargs):
        """
        Updates the environment's reward parameters at runtime.
        """
        print(f"Warning: BaseEnvironment.update_rewards called on {self.__class__.__name__}, but it is not implemented. Rewards were not updated.", file=sys.stderr)
        pass

    def get_human_action_map(self) -> Optional[Dict[int, Any]]:
        """
        Returns a mapping from input event keys (e.g., Pygame keys) to actions.
        """
        return None
