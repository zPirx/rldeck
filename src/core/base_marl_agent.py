# src/core/base_marl_agent.py

import os
import sys
from abc import abstractmethod
from typing import Any, Dict, List, Optional, Tuple

from src.core.base_agent import BaseAgent
from src.models.model_factory import ModelFactory
from src.agents.marl.marl_agent_config import MARLAgentConfig

class BaseMARLAgent(BaseAgent):
    """
    A generic abstract base class for any multi-agent team.

    This thin layer's primary role is to establish the contract for a team of
    agents that are trained together, such as managing the number of agents.
    """

    def __init__(self,
                 agent_config: MARLAgentConfig,
                 num_agents_in_team: int,
                 model_factory: ModelFactory,
                ):
        super().__init__(agent_config, model_factory)
        self.config: MARLAgentConfig = agent_config
        self.num_agents = num_agents_in_team

    @abstractmethod
    def _build_agent_networks(self):
        """
        Subclasses must implement this to construct the networks required
        for the specific MARL algorithm (e.g., actors, critics, Q-networks).
        """
        pass

    def save_state(self, save_dir_path: str) -> List[str]:
        """
        Saves the state for all agents in the team.
        This implementation assumes models are stored in lists like self.actors.
        Subclasses should override if they use a different model storage structure.
        """
        os.makedirs(save_dir_path, exist_ok=True)
        saved_files = []
        try:
            # This relies on the subclass populating these lists
            actors_to_save = getattr(self, 'actors', [])
            critics_to_save = getattr(self, 'critics', [])

            for i in range(self.num_agents):
                if i < len(actors_to_save):
                    actor_path = os.path.join(save_dir_path, f"actor_{i}.weights.h5")
                    actors_to_save[i].save_weights(actor_path)
                    saved_files.append(actor_path)

                if i < len(critics_to_save):
                    critic_path = os.path.join(save_dir_path, f"critic_{i}.weights.h5")
                    critics_to_save[i].save_weights(critic_path)
                    saved_files.append(critic_path)
        except Exception as e:
            print(f"Error saving MARL state: {e}", file=sys.stderr)
        return saved_files

    def load_state(self, load_dir_path: str, agent_config_override: Optional[MARLAgentConfig] = None):
        """
        Loads the state for all agents in the team.
        """
        if not os.path.isdir(load_dir_path):
            raise FileNotFoundError(f"MARL agent load directory not found: {load_dir_path}")

        if agent_config_override:
            self.config = agent_config_override
            self._build_agent_networks()  # Rebuild networks with the new config

        # This relies on the subclass populating these lists
        actors_to_load = getattr(self, 'actors', [])
        critics_to_load = getattr(self, 'critics', [])

        for i in range(self.num_agents):
            try:
                if i < len(actors_to_load):
                    actors_to_load[i].load_weights(os.path.join(load_dir_path, f"actor_{i}.weights.h5"))
            except Exception as e:
                print(f"Warning: Could not load actor {i} weights: {e}", file=sys.stderr)
            try:
                if i < len(critics_to_load):
                    critics_to_load[i].load_weights(os.path.join(load_dir_path, f"critic_{i}.weights.h5"))
            except Exception as e:
                print(f"Warning: Could not load critic {i} weights: {e}", file=sys.stderr)

        self.update_target_networks(tau=1.0) # Ensure target networks are synced after loading
