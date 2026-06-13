# src/core/base_player.py

from abc import ABC, abstractmethod
from typing import Any, Optional, Dict

class BasePlayer(ABC):
    """
    Abstract Base Class for any entity that can act in an environment.

    This provides a unified interface for different types of players, such as
    AI-controlled agents, human players, or simple scripted players.
    """
    def __init__(self, player_id: Any, config: Optional[Dict[str, Any]] = None):
        """
        Initializes the player.

        Args:
            player_id: A unique identifier for the player within the context
                       of a single game (e.g., integer 0, 1, ...).
            config: An optional dictionary for player-specific configuration.
        """
        self.player_id = player_id
        self.config = config if config is not None else {}

    @abstractmethod
    def get_action(self, observation: Any, legal_actions: Optional[Any] = None) -> Any:
        """
        Determines the next action to take based on the environment's observation.

        Args:
            observation: The raw observation provided by the environment for this player.
            legal_actions: An optional representation of the legal moves available.
                           The format is environment-dependent.

        Returns:
            The action to be taken by the player.
        """
        pass

    def set_train_mode(self, training_and_exploring: bool):
        """
        Informs the player about the current mode of operation.
        This is primarily for AI players to toggle their exploration strategy.
        This base implementation does nothing.
        """
        pass

    def end_episode(self, final_reward: Optional[float] = None):
        """
        A callback executed at the end of an episode.
        Useful for resetting internal states or performing end-of-episode logic.
        This base implementation does nothing.
        """
        pass

    @property
    def is_human(self) -> bool:
        """
        A property to easily identify if the player is human-controlled.
        This is useful for renderers or game loops that need to handle
        keyboard/mouse input specifically for this player.
        """
        return False
