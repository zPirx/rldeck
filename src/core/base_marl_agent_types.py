# src/core/base_marl_agent_types.py
# src/core/base_marl_agent_types.py ===
from abc import abstractmethod
from typing import List, Optional
import tensorflow as tf

from src.core.base_agent import BaseAgent
from src.core.base_marl_agent import BaseMARLAgent
from src.models.model_factory import ModelFactory
from src.agents.marl.marl_agent_config import MARLAgentConfig

class BaseMARLActorCriticAgent(BaseMARLAgent):
    """
    Abstract Base Class for Multi-Agent agents following an Actor-Critic paradigm.
    Manages common components like lists of actors, critics, and their targets.
    """
    def __init__(self,
                 agent_config: MARLAgentConfig,
                 num_agents_in_team: int,
                 model_factory: ModelFactory,
                ):
        super().__init__(agent_config, num_agents_in_team, model_factory)
        # Model containers
        self.actors: List[tf.keras.Model] = []
        self.target_actors: List[tf.keras.Model] = []
        self.critics: List[tf.keras.Model] = []
        self.target_critics: List[tf.keras.Model] = []

        # Optimizer containers
        self.actor_optimizers: List[tf.keras.optimizers.Optimizer] = []
        self.critic_optimizers: List[tf.keras.optimizers.Optimizer] = []

    def update_target_networks(self, tau: Optional[float] = None):
        """
        Performs a soft update on all target networks for all agents.
        """
        eff_tau = tau if tau is not None else self.config.tau
        for i in range(self.num_agents):
            if i < len(self.actors) and i < len(self.target_actors):
                new_actor_weights = [eff_tau * w + (1.0 - eff_tau) * tw for w, tw in zip(self.actors[i].get_weights(), self.target_actors[i].get_weights())]
                self.target_actors[i].set_weights(new_actor_weights)

            if i < len(self.critics) and i < len(self.target_critics):
                new_critic_weights = [eff_tau * w + (1.0 - eff_tau) * tw for w, tw in zip(self.critics[i].get_weights(), self.target_critics[i].get_weights())]
                self.target_critics[i].set_weights(new_critic_weights)


class BaseMARLValueBasedAgent(BaseMARLAgent):
    """
    Abstract Base Class for Multi-Agent agents following a Value-Based paradigm (e.g., QMIX).
    """
    def __init__(self,
                 agent_config: MARLAgentConfig,
                 num_agents_in_team: int,
                 model_factory: ModelFactory,
                ):
        super().__init__(agent_config, num_agents_in_team, model_factory)
        # This might contain lists of individual Q-networks, a mixing network, etc.
        # For now, it's a placeholder for the QMIX implementation.
        pass
