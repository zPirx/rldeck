# src/training/adaptive_reward_manager.py

import json
import numpy as np
import datetime
import os
import sys
import traceback
from typing import Any, Dict, List, Optional, cast
import collections

from src.core.base_env import BaseEnvironment
from .trainer_configs import AdaptiveRewardManagerConfig

class AdaptiveRewardManager:
    def __init__(self,
                 config: AdaptiveRewardManagerConfig,
                 output_log_dir: str,
                 trainer_instance_ref: Optional[Any] = None):
        self.config = config
        self.output_log_dir = output_log_dir
        self.trainer_ref = trainer_instance_ref
        self.adaptive_log_filepath = os.path.join(self.output_log_dir, "adaptive_rewards_log.jsonl")

        if self.config.enable_adaptive_rewards:
            try:
                with open(self.adaptive_log_filepath, 'a'): pass
            except Exception as e:
                print(f"Warning [AdaptiveRewardManager]: Could not create log file {self.adaptive_log_filepath}: {e}", flush=True)

    def check_and_apply_rules(self,
                             environment: BaseEnvironment,
                             episode_data_window: List[Dict[str, Any]],
                             current_episode_num: int,
                             current_agent_hps: Optional[Dict[str, Any]] = None):
        if not self.config.enable_adaptive_rewards or len(episode_data_window) < self.config.adapt_analysis_window_episodes:
            return

        metrics = self._calculate_metrics(episode_data_window)
        if hasattr(environment, 'get_current_reward_structure') and callable(environment.get_current_reward_structure):
            current_rewards = environment.get_current_reward_structure()
        else: return
        if current_rewards.get("potential_based_shaping", False): return

        delta_step, delta_closer, delta_further = 0.0, 0.0, 0.0
        rules_activated: List[str] = []
        grid_w = getattr(environment, 'grid_w', 10)

        for rule_key, rule_cfg in self.config.rules.items():
            if not rule_cfg.enable: continue
            if self._is_rule_triggered(rule_key, rule_cfg.thresholds, metrics, grid_w):
                rules_activated.append(rule_key)
                delta_step += rule_cfg.step_adjust
                delta_closer += rule_cfg.closer_adjust
                delta_further += rule_cfg.further_adjust

        if rules_activated and hasattr(environment, 'update_rewards') and callable(environment.update_rewards):
            rewards_to_update = self._calculate_new_rewards(current_rewards, delta_step, delta_closer, delta_further)
            if rewards_to_update:
                environment.update_rewards(**rewards_to_update)
                self._log_adaptation(current_episode_num, metrics, rules_activated, current_rewards, rewards_to_update, current_agent_hps)

    def _calculate_metrics(self, data: List[Dict[str, Any]]) -> Dict[str, float]:
        scores = [ep.get("score", 0.0) for ep in data]
        half_idx = len(scores) // 2
        score_change = np.mean(scores[half_idx:]) - np.mean(scores[:half_idx]) if half_idx > 0 else 0.0
        term_reasons = [ep.get("termination_reason", "unknown") for ep in data]
        term_counts = collections.Counter(term_reasons)
        total_terms = len(term_reasons)
        return {
            "avg_score_window": np.mean(scores) if scores else 0.0,
            "score_change_window": score_change,
            "timeout_perc_window": (term_counts.get("timeout", 0.0) / total_terms) * 100.0 if total_terms else 0.0,
            "collision_perc_window": (term_counts.get("collision", 0.0) / total_terms) * 100.0 if total_terms else 0.0,
            "inefficiency_ratio_window": np.mean([s / (sc + 1.0) for s, sc in zip([e.get("steps", 0) for e in data], scores)]) if scores else float('inf')
        }

    def _is_rule_triggered(self, key: str, thresholds: Dict[str, float], metrics: Dict[str, float], grid_w: int) -> bool:
        if key == "rule_a_low_score_plateau":
            return metrics["avg_score_window"] < thresholds.get("low_score_factor_vs_grid", 1.0) * grid_w and \
                   abs(metrics["score_change_window"]) < thresholds.get("abs_score_change_less_than", 0.5)
        if key == "rule_b_high_score_plateau":
            return metrics["avg_score_window"] >= thresholds.get("high_score_factor_vs_grid", 2.5) * grid_w and \
                   abs(metrics["score_change_window"]) < thresholds.get("abs_score_change_less_than", 0.75)
        if key == "rule_c_timeout_dominance":
            return metrics["timeout_perc_window"] > thresholds.get("timeout_percentage_greater_than", 60.0)
        if key == "rule_d_collision_dominance":
            return metrics["collision_perc_window"] > thresholds.get("collision_percentage_greater_than", 75.0)
        if key == "rule_e_inefficiency":
            return metrics["inefficiency_ratio_window"] > thresholds.get("inefficiency_ratio_greater_than", 8.0)
        return False

    def _calculate_new_rewards(self, current: Dict, ds: float, dc: float, df: float) -> Dict[str, float]:
        updates = {}
        new_step = np.clip(current.get("reward_step", 0.0) + ds, -0.1, 0.0)
        new_closer = np.clip(current.get("reward_closer", 0.0) + dc, 0.0, 1.0)
        new_further = np.clip(current.get("reward_further", 0.0) + df, -1.0, 0.0)
        if not np.isclose(new_step, current.get("reward_step", 0.0)): updates["reward_step"] = new_step
        if not np.isclose(new_closer, current.get("reward_closer", 0.0)): updates["reward_closer"] = new_closer
        if not np.isclose(new_further, current.get("reward_further", 0.0)): updates["reward_further"] = new_further
        return updates

    def _log_adaptation(self, ep_num: int, metrics: Dict, rules: List[str], before: Dict, applied: Dict, hps: Optional[Dict]):
        log_entry = {
            "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "episode_num_trigger": ep_num,
            "metrics": {k: round(v, 4) for k, v in metrics.items()},
            "rules_activated": rules,
            "rewards_before": {k: round(v, 5) for k, v in before.items() if k in ["reward_step", "reward_closer", "reward_further"]},
            "applied_reward_changes": {k: round(v, 5) for k, v in applied.items()},
            "agent_hps_at_adaptation": { "learning_rate": hps.get("learning_rate"), "epsilon_current": hps.get("epsilon_current") } if hps else None
        }
        try:
            with open(self.adaptive_log_filepath, 'a') as f: f.write(json.dumps(log_entry, sort_keys=True) + "\n")
        except Exception as e: print(f"Error writing to adaptive log: {e}", file=sys.stderr)
