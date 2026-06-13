# src/engine/features/core_grid/extractor.py

import numpy as np
from typing import Dict, Any

from src.core.base_feature_extractor import BaseFeatureExtractor
from src.core.component_registry import FEATURE_EXTRACTOR_REGISTRY
from src.engine.rulesets.snake.constants import Point, Direction

class CoreGridFeatureExtractor(BaseFeatureExtractor):
    """
    Calculates core features related to the agent's state on the grid,
    such as direction, immediate obstacles, and wall proximity.
    """
    def __init__(self, env_params: Dict, ruleset_params: Dict, config: Dict):
        super().__init__(env_params, ruleset_params, config)
        self._registry_name = "DangerSensor-v1"
        self.params = self.config.get("params", {})
        self.grid_w = self.env_params.get("grid_w", 10)
        self.grid_h = self.env_params.get("grid_h", 10)
        self._feature_size = self._calculate_feature_size()
        # N, NE, E, SE, S, SW, W, NW
        self._relative_8_way_base_deltas = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]

    def get_feature_shape_delta(self) -> int:
        return self._feature_size

    def _calculate_feature_size(self) -> int:
        size = 0
        if self.params.get("use_danger_features", True): size += 3
        if self.params.get("use_direction_one_hot", True): size += 4
        if self.params.get("use_wall_raycast_8_way_normalized", True): size += 8
        return size

    def extract(self, obs: Dict, agent_idx: int) -> np.ndarray:
        features = []

        head: Point = obs["my_head"]
        direction: Direction = obs["my_direction"]

        # Build a complete set of obstacles for this agent's perspective
        my_body_set = obs.get("my_body_set", set())
        opponent_body = obs.get("opponent_body_deque", set())
        all_obstacles = my_body_set.union(opponent_body)

        # === Feature Calculations ===
        if self.params.get("use_danger_features", True):
            # Check for immediate danger in front, to the relative right, and relative left
            dirs_map = {
                # Values are: [Point Straight, Point Right, Point Left]
                Direction.UP: [Point(head.x, head.y - 1), Point(head.x + 1, head.y), Point(head.x - 1, head.y)],
                Direction.DOWN: [Point(head.x, head.y + 1), Point(head.x - 1, head.y), Point(head.x + 1, head.y)],
                Direction.LEFT: [Point(head.x - 1, head.y), Point(head.x, head.y - 1), Point(head.x, head.y + 1)],
                Direction.RIGHT: [Point(head.x + 1, head.y), Point(head.x, head.y + 1), Point(head.x, head.y - 1)],
            }
            pts_to_check = dirs_map[direction]
            for pt in pts_to_check:
                is_danger = (
                    pt in all_obstacles or
                    not (0 <= pt.x < self.grid_w and 0 <= pt.y < self.grid_h)
                )
                features.append(1.0 if is_danger else 0.0)

        if self.params.get("use_direction_one_hot", True):
            dir_vec = [0.0, 0.0, 0.0, 0.0] # UP, DOWN, LEFT, RIGHT
            if direction == Direction.UP: dir_vec[0] = 1.0
            elif direction == Direction.DOWN: dir_vec[1] = 1.0
            elif direction == Direction.LEFT: dir_vec[2] = 1.0
            elif direction == Direction.RIGHT: dir_vec[3] = 1.0
            features.extend(dir_vec)

        if self.params.get("use_wall_raycast_8_way_normalized", True):
            for dx, dy in self._relative_8_way_base_deltas:
                dist = 1
                current_pos = Point(head.x + dx, head.y + dy)
                while 0 <= current_pos.x < self.grid_w and 0 <= current_pos.y < self.grid_h:
                    dist += 1
                    current_pos = Point(current_pos.x + dx, current_pos.y + dy)
                features.append(1.0 / dist)

        return np.array(features, dtype=np.float32)

FEATURE_EXTRACTOR_REGISTRY.register("DangerSensor-v1", CoreGridFeatureExtractor)
