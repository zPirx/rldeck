# src/core/base_ruleset.py

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Tuple, Optional
import typing

# Forward-declare the environment class to avoid circular imports
if typing.TYPE_CHECKING:
    from src.engine.environments.grid_world.grid_world_env import GridWorldEnv

class BaseRuleSet(ABC):
    """
    Abstract Base Class for all game mode rulesets.

    A ruleset contains the complete game logic (objectives, physics, rewards,
    termination conditions) that operates within a generic GridWorldEnv engine.
    """

    def __init__(self, env_engine: "GridWorldEnv", ruleset_config: Dict[str, Any]):
        self.engine = env_engine
        self.config = ruleset_config

    @abstractmethod
    def initialize_state(self) -> None:
        """
        Called on environment reset. This method should clear any old state and
        set up the initial entities (agents, food, walls, etc.) on the grid.
        """
        pass

    @abstractmethod
    def process_actions(self, actions: List[Any]) -> None:
        """
        Processes the actions from all agents for the current step. This is where
        the ruleset defines what an action means (e.g., move, shoot, etc.) and
        updates the state of the entities accordingly.
        """
        pass

    @abstractmethod
    def update_state(self) -> None:
        """
        Called after actions are processed. This method handles any automatic
        state changes that happen each tick (e.g., snake tails following heads,
        projectiles moving).
        """
        pass

    @abstractmethod
    def check_terminations(self) -> Tuple[Dict[Any, bool], Dict[Any, bool], Dict[str, Any]]:
        """
        Checks for game-over conditions (e.g., collisions, timeouts, objectives met).

        Returns:
            A tuple containing (terminated_dict, truncated_dict, info_dict).
        """
        pass

    @abstractmethod
    def calculate_rewards(self) -> List[float]:
        """
        Calculates the rewards for each agent based on the events of the current step.
        """
        pass

    @abstractmethod
    def get_observations(self) -> List[Dict[str, Any]]:
        """
        Generates the raw observation dictionary for each agent based on the
        current game state. This is what feature extractors will consume.
        """
        pass

    @property
    @abstractmethod
    def action_space(self) -> Any:
        """The action space for the game mode (single or tuple for multi-agent)."""
        pass

    @property
    @abstractmethod
    def observation_space(self) -> Any:
        """The observation space for the game mode (single or tuple for multi-agent)."""
        pass
