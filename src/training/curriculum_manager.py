# src/training/curriculum_manager.py

"""
Curriculum Learning Manager for Snake RL.

Core Idea
---------
The environment difficulty (snake start length) increases as the agent demonstrates
mastery at the current level. This forces the agent to practice long-snake survival
from the start of training, building Q-value estimates for states it would otherwise
only encounter rarely in the tail end of an episode.
"""

import collections
import logging
from typing import List, Optional, Dict, Any

from src.training.trainer_configs import CurriculumConfig, CurriculumStageConfig

logger = logging.getLogger(__name__)

class CurriculumManager:
    """
    Tracks agent performance and adjusts the start_length parameter
    passed to the SnakeRuleSet on each episode reset.

    Usage
    -----
    1. Instantiate once in the trainer.
    2. Call `get_start_length()` before each episode reset.
    3. Call `record_episode(score)` after each episode finishes.
    """

    def __init__(self, config: CurriculumConfig, grid_area: int):
        self.config = config
        self.grid_area = grid_area  # max possible score = grid_area - 3

        self._current_stage_idx: int = 0
        self._score_history: collections.deque = collections.deque(
            maxlen=config.rolling_window
        )
        self._episodes_above_threshold: int = 0
        self._episodes_below_demotion: int = 0
        self._total_episodes: int = 0
        self._stage_change_log: List[Dict[str, Any]] =[]

    @property
    def current_stage(self) -> CurriculumStageConfig:
        return self.config.stages[self._current_stage_idx]

    @property
    def current_stage_idx(self) -> int:
        return self._current_stage_idx

    @property
    def num_stages(self) -> int:
        return len(self.config.stages)

    @property
    def is_at_final_stage(self) -> bool:
        return self._current_stage_idx >= self.num_stages - 1

    def get_start_length(self) -> int:
        """
        Returns the snake start length for the next episode.
        Call this immediately before env.reset().
        """
        return self.current_stage.start_length

    def get_rolling_avg(self) -> float:
        if not self._score_history:
            return 0.0
        return sum(self._score_history) / len(self._score_history)

    def record_episode(self, score: float) -> Optional[str]:
        """
        Records the episode score and checks for stage transitions.

        Returns a log message string if the stage changed, else None.
        """
        self._score_history.append(score)
        self._total_episodes += 1

        if not self.config.enabled:
            return None

        # Need a full window before making promotion decisions
        if len(self._score_history) < min(self.config.promotion_window, self.config.rolling_window):
            return None

        rolling_avg = self.get_rolling_avg()
        threshold = self.current_stage.promotion_threshold

        # --- Promotion Check ---
        if not self.is_at_final_stage:
            if rolling_avg >= threshold:
                self._episodes_above_threshold += 1
            else:
                self._episodes_above_threshold = 0

            if self._episodes_above_threshold >= self.config.promotion_window:
                return self._promote()

        # --- Demotion Check ---
        if self.config.demotion_enabled and self._current_stage_idx > 0:
            demotion_threshold = threshold * self.config.demotion_threshold_fraction
            if rolling_avg < demotion_threshold:
                self._episodes_below_demotion += 1
            else:
                self._episodes_below_demotion = 0

            if self._episodes_below_demotion >= self.config.promotion_window:
                return self._demote()

        return None

    def _promote(self) -> str:
        old_stage = self.current_stage
        self._current_stage_idx = min(
            self._current_stage_idx + 1, self.num_stages - 1
        )
        new_stage = self.current_stage
        self._episodes_above_threshold = 0
        self._episodes_below_demotion = 0

        msg = (
            f"[CURRICULUM] Stage {self._current_stage_idx - 1} → {self._current_stage_idx} | "
            f"Rolling avg: {self.get_rolling_avg():.2f} >= {old_stage.promotion_threshold:.1f} | "
            f"Start length: {old_stage.start_length} → {new_stage.start_length} | "
            f"{new_stage.description}"
        )
        self._stage_change_log.append({
            "episode": self._total_episodes,
            "direction": "promote",
            "from_stage": self._current_stage_idx - 1,
            "to_stage": self._current_stage_idx,
            "rolling_avg": self.get_rolling_avg(),
        })
        logger.info(msg)
        return msg

    def _demote(self) -> str:
        old_stage = self.current_stage
        self._current_stage_idx = max(self._current_stage_idx - 1, 0)
        new_stage = self.current_stage
        self._episodes_below_demotion = 0
        self._episodes_above_threshold = 0

        msg = (
            f"[CURRICULUM] Stage {self._current_stage_idx + 1} → {self._current_stage_idx} (DEMOTION) | "
            f"Rolling avg: {self.get_rolling_avg():.2f} | "
            f"Start length: {old_stage.start_length} → {new_stage.start_length}"
        )
        self._stage_change_log.append({
            "episode": self._total_episodes,
            "direction": "demote",
            "from_stage": self._current_stage_idx + 1,
            "to_stage": self._current_stage_idx,
            "rolling_avg": self.get_rolling_avg(),
        })
        logger.info(msg)
        return msg

    def get_status_dict(self) -> Dict[str, Any]:
        """Snapshot of curriculum state for IPC / logging."""
        return {
            "curriculum_enabled": self.config.enabled,
            "stage_idx": self._current_stage_idx,
            "stage_total": self.num_stages,
            "start_length": self.get_start_length(),
            "rolling_avg": round(self.get_rolling_avg(), 2),
            "promotion_threshold": self.current_stage.promotion_threshold,
            "episodes_above_threshold": self._episodes_above_threshold,
            "promotion_window": self.config.promotion_window,
            "description": self.current_stage.description,
        }

    def get_stage_change_log(self) -> List[Dict[str, Any]]:
        return list(self._stage_change_log)
