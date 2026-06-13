# src/players/lookahead_player.py
import numpy as np
import tensorflow as tf
from typing import Any, Dict, Optional

from src.core.base_player import BasePlayer
from src.core.base_agent import BaseAgent
from src.engine.features.composed_feature_extractor import ComposedFeatureExtractor

class LookaheadPlayer(BasePlayer):
    """
    Uses a trained RL agent as a heuristic for a batched, exact N-step lookahead.
    It simulates all possible paths up to 'depth', accumulates actual game rewards,
    and uses a SINGLE batched TensorFlow call for extreme speed.
    """
    def __init__(self, player_id: Any, agent: BaseAgent, feature_extractor: ComposedFeatureExtractor,
                 ruleset_instance: Any, depth: int = 3,
                 config: Optional[Dict[str, Any]] = None):
        super().__init__(player_id, config)
        self.agent = agent
        self.feature_extractor = feature_extractor
        self.ruleset = ruleset_instance
        self.depth = depth
        self.gamma = getattr(self.agent.config, 'gamma', 0.99)

    def get_action(self, raw_observation_for_player: Any, legal_actions: Optional[Any] = None) -> Any:
        agent_idx = self.player_id if isinstance(self.player_id, int) else 0

        is_rust = hasattr(self.ruleset, '_rust_env')
        leaves = []
        queue =[]

        if is_rust:
            initial_state = self.ruleset.clone_game_state()
            for action in [0, 1, 2]:
                self.ruleset.restore_game_state(initial_state)
                obs, step_reward, is_dead, info = self.ruleset._rust_env.step_and_extract(action)
                state_after = self.ruleset.clone_game_state()
                queue.append((state_after, step_reward, action, 1, is_dead, obs))
        else:
            initial_state = self.ruleset.clone_state()
            for action in [0, 1, 2]:
                self.ruleset.restore_state(initial_state)
                actions = [0] * len(self.ruleset.snakes)
                actions[agent_idx] = action
                self.ruleset.process_actions(actions)
                self.ruleset.update_state()
                step_reward = self.ruleset.calculate_rewards()[agent_idx]
                term_dict, _, _ = self.ruleset.check_terminations()
                is_dead = term_dict.get("__all__", term_dict.get(agent_idx, False))
                state_after = self.ruleset.clone_state()
                queue.append((state_after, step_reward, action, 1, is_dead, None))

        while queue:
            state, acc_reward, first_act, current_depth, is_dead, saved_obs = queue.pop(0)

            if is_dead or current_depth == self.depth:
                leaves.append((state, acc_reward, first_act, current_depth, is_dead, saved_obs))
                continue

            for next_act in [0, 1, 2]:
                if is_rust:
                    self.ruleset.restore_game_state(state)
                    obs, step_reward, next_is_dead, info = self.ruleset._rust_env.step_and_extract(next_act)
                    next_state = self.ruleset.clone_game_state()
                    new_acc_reward = acc_reward + (self.gamma ** current_depth) * step_reward
                    queue.append((next_state, new_acc_reward, first_act, current_depth + 1, next_is_dead, obs))
                else:
                    self.ruleset.restore_state(state)
                    actions = [0] * len(self.ruleset.snakes)
                    actions[agent_idx] = next_act
                    self.ruleset.process_actions(actions)
                    self.ruleset.update_state()
                    step_reward = self.ruleset.calculate_rewards()[agent_idx]
                    term_dict, _, _ = self.ruleset.check_terminations()
                    next_is_dead = term_dict.get("__all__", term_dict.get(agent_idx, False))
                    next_state = self.ruleset.clone_state()
                    new_acc_reward = acc_reward + (self.gamma ** current_depth) * step_reward
                    queue.append((next_state, new_acc_reward, first_act, current_depth + 1, next_is_dead, None))

        alive_leaves = [l for l in leaves if not l[4]]

        if not alive_leaves:
            best_death = max(leaves, key=lambda l: (l[3], l[1]))
            if is_rust: self.ruleset.restore_game_state(initial_state)
            else: self.ruleset.restore_state(initial_state)
            return best_death[2]

        batch_features =[]
        for leaf in alive_leaves:
            if is_rust:
                batch_features.append(leaf[5]) # Pre-extracted!
            else:
                self.ruleset.restore_state(leaf[0])
                obs = self.ruleset.get_observations()[agent_idx]
                feat = self.feature_extractor.extract(obs, agent_idx)
                batch_features.append(feat)

        batch_tensor = tf.convert_to_tensor(np.array(batch_features), dtype=tf.float32)
        model_output = self.agent.model(batch_tensor, training=False)
        q_tensors = model_output.get("q_values") if isinstance(model_output, dict) else model_output

        if hasattr(self.agent, 'action_strategy') and hasattr(self.agent.action_strategy, 'z_atoms') and self.agent.action_strategy.z_atoms is not None:
            if len(q_tensors.shape) == 3:
                q_tensors = tf.reduce_sum(q_tensors * self.agent.action_strategy.z_atoms, axis=2)

        max_qs = tf.reduce_max(q_tensors, axis=1).numpy()

        best_action = 0
        best_total_value = -float('inf')

        for i, leaf in enumerate(alive_leaves):
            _, acc_reward, first_act, current_depth, _, _ = leaf
            q_val = max_qs[i]
            total_value = acc_reward + (self.gamma ** current_depth) * q_val
            if total_value > best_total_value:
                best_total_value = total_value
                best_action = first_act

        if is_rust: self.ruleset.restore_game_state(initial_state)
        else: self.ruleset.restore_state(initial_state)
        return best_action


    def set_train_mode(self, training_and_exploring: bool):
        pass # Lookahead is inference only
