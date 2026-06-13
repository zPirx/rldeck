# src/players/ai_player.py

from typing import Any, Optional, Dict, Union
import numpy as np

from src.core.base_player import BasePlayer
from src.core.base_agent import BaseAgent
from src.engine.features.composed_feature_extractor import ComposedFeatureExtractor

class AIPlayer(BasePlayer):
    def __init__(self,
                 player_id: Any,
                 agent: BaseAgent,
                 feature_extractor: ComposedFeatureExtractor,
                 config: Optional[Dict[str, Any]] = None):
        super().__init__(player_id, config)
        if not isinstance(agent, BaseAgent):
            raise TypeError(f"AIPlayer 'agent' must be an instance of BaseAgent, got {type(agent)}")
        if not isinstance(feature_extractor, ComposedFeatureExtractor):
            raise TypeError(f"AIPlayer 'feature_extractor' must be an instance of BaseFeatureExtractor, got {type(feature_extractor)}")

        self.agent = agent
        self.feature_extractor = feature_extractor
        self.is_exploring_mode = True # Default behavior (for training data collection)
        self._original_epsilon_for_eval_mode: Optional[float] = None # For DQNAgent epsilon restore

    def get_action(self, raw_observation_for_player: Any, legal_actions: Optional[Any] = None) -> Any:
        # The player_id in the context of the arena/game loop IS the agent_idx.
        agent_idx_for_fe = self.player_id if isinstance(self.player_id, int) else 0

        try:
            features = self.feature_extractor.extract(raw_observation_for_player, agent_idx=agent_idx_for_fe)
        except Exception as e:
            # Re-raise with more context for easier debugging
            raise RuntimeError(f"Error during AIPlayer feature extraction for player {self.player_id}: {e}") from e

        # For MARL agents like MADDPGAgent, the agent.choose_action needs the agent_idx
        # to select the correct actor network.
        if hasattr(self.agent, 'num_agents') and self.agent.num_agents > 1: # Heuristic for MARL BaseAgent
            if not isinstance(self.player_id, int):
                raise ValueError("AIPlayer with a MARL agent expects an integer player_id (agent_idx).")
            return self.agent.choose_action(self.player_id, features, explore=self.is_exploring_mode)
        else: # Single agent
            return self.agent.choose_action(features, explore=self.is_exploring_mode)

    def set_train_mode(self, training_and_exploring: bool):
        self.is_exploring_mode = training_and_exploring
        # Pass this mode down to the agent if it has a specific method
        if hasattr(self.agent, 'set_train_mode'):
            self.agent.set_train_mode(training_and_exploring)
        else: # Fallback for agents like DQNAgent managing epsilon directly
            is_agent_noisy = False
            if hasattr(self.agent, 'config'):
                 is_agent_noisy = getattr(self.agent.config, 'use_noisy_nets_in_model', getattr(self.agent, 'use_noisy_nets_in_model', False))


            if hasattr(self.agent, 'epsilon') and not is_agent_noisy:
                if not training_and_exploring: # Eval mode
                    if self._original_epsilon_for_eval_mode is None: # Store only if not already in eval mode
                        self._original_epsilon_for_eval_mode = self.agent.epsilon
                    self.agent.epsilon = 0.0
                elif self._original_epsilon_for_eval_mode is not None: # Back to training
                    self.agent.epsilon = self._original_epsilon_for_eval_mode
                    self._original_epsilon_for_eval_mode = None


    def end_episode(self, final_reward: Optional[float] = None):
        if hasattr(self.agent, 'reset_per_episode'):
            self.agent.reset_per_episode()
        # Some agents might have other end-of-episode logic
        if hasattr(self.agent, 'end_episode_custom_logic'):
             self.agent.end_episode_custom_logic(final_reward)
