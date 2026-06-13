# src/engine/features/multi_agent/extractor.py

import numpy as np
import math
from typing import Dict, Any, Optional

from src.core.base_feature_extractor import BaseFeatureExtractor
from src.core.component_registry import FEATURE_EXTRACTOR_REGISTRY
from src.engine.rulesets.snake.constants import Point, Direction

class MultiAgentFeatureExtractor(BaseFeatureExtractor):
    """
    Calculates features related to an opponent agent in a multi-agent environment.
    """
    def __init__(self, env_params: Dict, ruleset_params: Dict, config: Dict):
        super().__init__(env_params, ruleset_params, config)
        self._registry_name = "OpponentSensor-v1"
        self.params = self.config.get("params", {})
        self.grid_w = self.env_params.get("grid_w", 10)
        self.grid_h = self.env_params.get("grid_h", 10)
        self._feature_size = self._calculate_feature_size()
        self._relative_8_way_base_deltas = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]

    def get_feature_shape_delta(self) -> int:
        return self._feature_size

    def _calculate_feature_size(self) -> int:
        size = 0
        if self.params.get("use_opponent_relative_pos", True): size += 2
        if self.params.get("use_opponent_direction_one_hot", True): size += 4
        if self.params.get("use_opponent_head_dist_norm", True): size += 1
        # Add other MARL feature sizes here if they are implemented
        return size

    def extract(self, obs: Dict, agent_idx: int) -> np.ndarray:
        features = []

        my_head: Point = obs["my_head"]
        opponent_head: Optional[Point] = obs.get("opponent_head")
        opponent_direction: Optional[Direction] = obs.get("opponent_direction")

        # If opponent is not alive or not present, return zeroed features
        if opponent_head is None:
            return np.zeros(self.get_feature_shape_delta(), dtype=np.float32)

        # === Feature Calculations ===
        if self.params.get("use_opponent_relative_pos", True):
            rel_x = (opponent_head.x - my_head.x) / self.grid_w
            rel_y = (opponent_head.y - my_head.y) / self.grid_h
            features.extend([rel_x, rel_y])

        if self.params.get("use_opponent_direction_one_hot", True):
            dir_vec = [0.0, 0.0, 0.0, 0.0]
            if opponent_direction:
                if opponent_direction == Direction.UP: dir_vec[0] = 1.0
                elif opponent_direction == Direction.DOWN: dir_vec[1] = 1.0
                elif opponent_direction == Direction.LEFT: dir_vec[2] = 1.0
                elif opponent_direction == Direction.RIGHT: dir_vec[3] = 1.0
            features.extend(dir_vec)

        if self.params.get("use_opponent_head_dist_norm", True):
            dist = (abs(my_head.x - opponent_head.x) + abs(my_head.y - opponent_head.y)) / (self.grid_w + self.grid_h)
            features.append(dist)

        return np.array(features, dtype=np.float32)

FEATURE_EXTRACTOR_REGISTRY.register("OpponentSensor-v1", MultiAgentFeatureExtractor)
