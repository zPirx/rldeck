# src/engine/environments/grid_world/grid_world_env.py
import numpy as np
import random
from typing import Any, Tuple, Dict, Optional, List, Union

from src.core.base_env import BaseEnvironment
from src.core.component_registry import ENV_REGISTRY, RULESET_REGISTRY
from src.core.base_ruleset import BaseRuleSet
from src.core.errors import ConfigError, EnvironmentError


class GridWorldEnv(BaseEnvironment):
    """
    The core Grid World Engine.
    This environment is 'dumb' and contains no game-specific logic. It acts as
    a host for a 'RuleSet' which defines the actual game being played, managing
    only the grid dimensions and a generic list of entities.
    """
    def __init__(self,
                 env_config_dict: Dict[str, Any],
                 ruleset_config_dict: Dict[str, Any],
                 # feature_set_configs_list is not used by the generic engine itself
                 # but is kept for signature consistency in the session builder.
                 feature_set_configs_list: List[Dict[str, Any]]):

        super().__init__(env_config_dict)

        # Basic engine parameters are parsed from the config.
        self.grid_w = self.config.get("grid_w")
        self.grid_h = self.config.get("grid_h")
        self._num_agents = self.config.get("num_agents", 1)

        # The ruleset is dynamically loaded and holds all game-specific logic.
        self.ruleset: BaseRuleSet = self._load_ruleset(ruleset_config_dict)

        # Generic state managed by the engine. The ruleset populates and modifies this.
        self.entities: List[Dict[str, Any]] = []
        self.frame_iteration: int = 0
        self.renderer = None # Renderer is managed externally.
        self.renderer_config_override = env_config_dict.get("renderer_config")

    def _load_ruleset(self, ruleset_config: Dict[str, Any]) -> BaseRuleSet:
        """Dynamically loads and instantiates the specified ruleset."""
        ruleset_id = ruleset_config.get("ruleset_id")
        if not ruleset_id:
            raise ConfigError("ruleset_config must contain a 'ruleset_id'.")

        RuleSetClass = RULESET_REGISTRY.get(ruleset_id)
        return RuleSetClass(self, ruleset_config)

    @property
    def action_space(self) -> Any:
        """Delegates action_space to the active ruleset."""
        return self.ruleset.action_space

    @property
    def observation_space(self) -> Any:
        """Delegates observation_space to the active ruleset."""
        return self.ruleset.observation_space

    @property
    def num_agents(self) -> int:
        """Returns the number of agents this environment is configured for."""
        return self._num_agents

    def reset(self, seed: Optional[int] = None, options: Optional[Dict] = None) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Resets the engine state and delegates state initialization to the ruleset.
        """
        self.frame_iteration = 0
        self.entities.clear()

        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)

        # The ruleset is responsible for setting up the initial game board.
        self.ruleset.initialize_state()

        # The ruleset generates the initial observations and info dict.
        observations = self.ruleset.get_observations()
        _, _, info = self.ruleset.check_terminations()

        return observations, info

    def step(self, actions: List[Any]) -> Tuple[List[Dict[str, Any]], List[float], Dict[Any, bool], Dict[Any, bool], Dict[str, Any]]:
        """
        Advances the game by one step, delegating all logic to the ruleset.
        """
        self.frame_iteration += 1

        # Delegate all game logic processing to the ruleset.
        self.ruleset.process_actions(actions)
        self.ruleset.update_state()
        rewards = self.ruleset.calculate_rewards()
        terminated, truncated, info = self.ruleset.check_terminations()
        next_observations = self.ruleset.get_observations()

        return next_observations, rewards, terminated, truncated, info

    def render(self, mode: str = 'human', **kwargs) -> Optional[np.ndarray]:
        """
        Handles rendering requests. The actual rendering logic is typically
        managed by an external renderer class that receives the game state.
        This method is a placeholder for compatibility.
        """
        if self.renderer:
            game_state = self.ruleset.get_render_state()
            return self.renderer.render_frame(mode=mode, game_state_override=game_state)
        return None

    def close(self):
        """Closes any open resources, like a renderer display window."""
        if self.renderer:
            self.renderer.close_display()
            self.renderer = None

    def get_hyperparameters(self) -> Dict[str, Any]:
        """Returns the engine's configuration dictionary."""
        return self.config

# Register the generic engine with the framework's component registry.
ENV_REGISTRY.register("grid_world_v1", GridWorldEnv)
