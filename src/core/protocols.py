# src/core/protocols.py
from typing import Any, Dict, Protocol, Union, List, Optional
import numpy as np

class Agent(Protocol):
    """
    The unified interface that all agents must implement.
    This allows the Trainer to be agnostic of the underlying algorithm (DQN, PPO, etc.).
    """

    def act(self, obs: Any, explore: bool = True) -> Any:
        """
        Select an action based on the observation.

        Args:
            obs: The observation from the environment (numpy array or dict).
            explore: Whether to use exploration strategies (e.g. epsilon-greedy).

        Returns:
            The action to take (int, float, or array).
        """
        ...

    def update(self, batch: Dict[str, Any]) -> Dict[str, float]:
        """
        Perform a learning update using a batch of data.

        Args:
            batch: A dictionary containing 'obs', 'actions', 'rewards', 'next_obs', 'dones', etc.

        Returns:
            A dictionary of metrics (e.g. {"loss": 0.5, "q_value": 10.2}).
        """
        ...

    def save(self, path: str) -> List[str]:
        """
        Save the agent's state to the filesystem.

        Args:
            path: The base path/prefix for saving files.

        Returns:
            A list of saved file paths.
        """
        ...

    def load(self, path: str) -> None:
        """
        Load the agent's state from the filesystem.

        Args:
            path: The base path/prefix to load from.
        """
        ...

    def get_hyperparameters(self) -> Dict[str, Any]:
        """
        Return the current hyperparameters for logging/saving.
        """
        ...
