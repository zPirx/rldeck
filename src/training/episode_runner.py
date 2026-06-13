# src/training/episode_runner.py
import time
import numpy as np
import collections
from typing import Any, Dict, List, Optional, Tuple, Callable, cast, Generator
import threading

from src.core.base_env import BaseEnvironment
from src.core.base_agent import BaseAgent
from src.core.base_agent_types import BaseOnPolicyAgent, Experience
from src.engine.features.composed_feature_extractor import ComposedFeatureExtractor
from .trainer_configs import TrainerConfig
from src.engine.rulesets.snake.snake_renderer import PygameSnakeRenderer

class EpisodeRunner:
    def __init__(self,
                 environment: BaseEnvironment,
                 agents: List[BaseAgent],
                 feature_extractors: List[ComposedFeatureExtractor],
                 replay_buffer: Any,
                 trainer_config: TrainerConfig,
                 run_config_full: Dict[str, Any]):
        self.environment = environment
        self.agents = agents
        self.feature_extractors = feature_extractors
        self.replay_buffer = replay_buffer
        self.trainer_config = trainer_config
        self.run_config_full = run_config_full
        self.num_agents = self.environment.num_agents
        self.is_marl = self.num_agents > 1
        self.is_on_policy = isinstance(agents[0], BaseOnPolicyAgent)

        renderer_config = {
            "grid_w": getattr(self.environment, 'grid_w', 10),
            "grid_h": getattr(self.environment, 'grid_h', 10),
            "is_marl": self.is_marl,
            "block_size": 16
        }
        if hasattr(self.environment, 'renderer_config_override') and self.environment.renderer_config_override:
            renderer_config.update(self.environment.renderer_config_override)

        self.renderer = PygameSnakeRenderer(self.environment, renderer_config)

    def _extract_features(self, raw_obs_list: List[Any]) -> List[np.ndarray]:
        res =[]
        for i, fe in enumerate(self.feature_extractors):
            if isinstance(raw_obs_list[i], np.ndarray):
                res.append(raw_obs_list[i])
            else:
                res.append(fe.extract(raw_obs_list[i], agent_idx=i))
        return res

    def _get_actions(self, features_list: List[np.ndarray], explore: bool = True) -> List[Any]:
        actions = []
        for i in range(self.num_agents):
            agent = self.agents[0]
            if self.is_marl:
                action = agent.choose_action(agent_idx=i, local_observation=features_list[i], explore=explore)
            else:
                action = agent.choose_action(features_list[i], explore=explore)
            actions.append(action)
        return actions

    def _store_experience(self, current_features_list: List[np.ndarray], actions_list: List[Any],
                          rewards_list: List[float], next_features_list: List[np.ndarray],
                          terminated: Dict, truncated: Dict,
                          current_raw_obs_list: List[Dict], next_raw_obs_list: List[Dict],
                          on_policy_trajectory: Optional[List] = None):
        done = terminated.get("__all__", False) or truncated.get("__all__", False)

        if self.is_marl:
            g_state_curr = self.environment.get_global_state(current_raw_obs_list) or np.concatenate(current_features_list)
            g_state_next = self.environment.get_global_state(next_raw_obs_list) or np.concatenate(next_features_list)
            exp_dict = {"done": float(done), "global_states": g_state_curr, "next_global_states": g_state_next}
            for i in range(self.num_agents):
                exp_dict.update({
                    f"obs{i}": current_features_list[i], f"act{i}": actions_list[i],
                    f"rew{i}": float(rewards_list[i]), f"next_obs{i}": next_features_list[i]
                })
            self.replay_buffer.add(exp_dict)
        else:
            processed_exp = self.agents[0].remember_experience(
                current_features_list[0], actions_list[0], rewards_list[0], next_features_list[0], done,
                current_raw_obs_list[0], next_raw_obs_list[0]
            )

            if processed_exp is None:
                return

            if isinstance(self.agents[0], BaseOnPolicyAgent):
                if on_policy_trajectory is not None:
                    on_policy_trajectory.append(processed_exp)
            else:
                # The agent can return a single Experience or a list of them.
                if isinstance(processed_exp, list):
                    for exp in processed_exp:
                        self.replay_buffer.add(exp)
                else:
                    self.replay_buffer.add(processed_exp)

    def run_episode(self, episode_num: int,
                    should_render: bool, ipc_stop_event: threading.Event
                   ) -> Generator[Dict[str, Any], None, Dict[str, Any]]:
        for agent in self.agents:
            agent.reset_per_episode()
        seed = self.run_config_full.get("metadata", {}).get("random_seed")
        raw_obs_list, infos = self.environment.reset(seed=seed + episode_num if seed is not None else None)
        features_list = self._extract_features(raw_obs_list)

        steps = 0
        terminated, truncated = False, False
        max_steps = self.trainer_config.max_steps_per_episode or float('inf')
        final_infos_package = infos.copy()

        while not (terminated or truncated) and steps < max_steps:
            if ipc_stop_event.is_set():
                break

            actions_list = self._get_actions(features_list, explore=True)
            next_raw_obs_list, rewards_list, term_dict, trunc_dict, infos = self.environment.step(actions_list)
            next_features_list = self._extract_features(next_raw_obs_list)

            final_infos_package.update(infos)

            yield {
                "step": steps,
                "features": features_list,
                "actions": actions_list,
                "rewards": rewards_list,
                "next_features": next_features_list,
                "term_dict": term_dict,
                "trunc_dict": trunc_dict,
                "raw_obs": raw_obs_list,
                "next_raw_obs": next_raw_obs_list
            }

            steps += 1
            features_list, raw_obs_list = next_features_list, next_raw_obs_list

            if should_render:
                if hasattr(self.environment, "get_render_state"):
                    game_state = self.environment.get_render_state()
                else:
                    game_state = self.environment.ruleset.get_render_state()
                frame = self.renderer.render_frame(mode='rgb_array', game_state_override=game_state)
                if "frames" not in final_infos_package:
                    final_infos_package["frames"] = []
                if frame is not None:
                    final_infos_package["frames"].append(frame)

            terminated = term_dict.get("__all__", False)
            truncated = trunc_dict.get("__all__", False)

        final_infos_package["steps"] = steps
        return final_infos_package

    def _create_episode_summary(self, ep_num: int, infos: Dict) -> Dict[str, Any]:
        summary = {"episode_num_trainer": ep_num, **infos}
        info_all = infos.get("__all__", infos)
        max_steps = self.trainer_config.max_steps_per_episode or float('inf')
        summary["termination_reason"] = info_all.get("termination_reason", "max_steps_reached" if infos.get("steps", 0) >= max_steps else "unknown")
        if self.is_marl:
            summary.update({
                "score_agent0": infos.get(0, {}).get("score", 0.0),
                "score_agent1": infos.get(1, {}).get("score", 0.0),
                "winner": info_all.get("winner", -1)
            })
        else:
            summary["score"] = infos.get(0, {}).get("score", 0.0)
        return summary
