# src/engine/features/objective/extractor.py

import numpy as np
import math
from typing import Dict, Any, Optional, Tuple
from collections import deque

from src.core.base_feature_extractor import BaseFeatureExtractor
from src.core.component_registry import FEATURE_EXTRACTOR_REGISTRY
from src.engine.rulesets.snake.constants import Point

# A self-contained Breadth-First Search (BFS) for pathfinding.
def _bfs_path_exists(start: Point, target: Point, occupied: set, gw: int, gh: int) -> bool:
    if not (0 <= start.x < gw and 0 <= start.y < gh) or start in occupied:
        return False
    if start == target:
        return True
    q, visited = deque([start]), {start}
    while q:
        curr = q.popleft()
        for dx, dy in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            nxt = Point(curr.x + dx, curr.y + dy)
            if nxt == target:
                return True
            if 0 <= nxt.x < gw and 0 <= nxt.y < gh and nxt not in occupied and nxt not in visited:
                visited.add(nxt)
                q.append(nxt)
    return False

class ObjectiveFeatureExtractor(BaseFeatureExtractor):
    """
    Calculates features related to the primary objective (e.g., food).
    """
    def __init__(self, env_params: Dict, ruleset_params: Dict, config: Dict):
        super().__init__(env_params, ruleset_params, config)
        self._registry_name = "FoodSensor-v1"
        self.params = self.config.get("params", {})
        self.grid_w = self.env_params.get("grid_w", 10)
        self.grid_h = self.env_params.get("grid_h", 10)
        self._feature_size = self._calculate_feature_size()

    def get_feature_shape_delta(self) -> int:
        return self._feature_size

    def _calculate_feature_size(self) -> int:
        size = 0
        if self.params.get("use_objective_relative_pos_normalized", True): size += 2
        if self.params.get("use_objective_angle_sin_cos", True): size += 2
        if self.params.get("use_pathfinding_to_objective_exists", True): size += 1
        return size

    def extract(self, obs: Dict, agent_idx: int) -> np.ndarray:
        features = []

        head: Optional[Point] = obs.get("my_head")
        food: Optional[Point] = obs.get("food_pos")

        # If there's no objective or the agent is dead, return zeroed features
        if food is None or head is None:
            return np.zeros(self.get_feature_shape_delta(), dtype=np.float32)

        # Build the set of all obstacles on the grid
        my_body_set = obs.get("my_body_set", set())
        opponent_body = obs.get("opponent_body_deque", deque())
        all_obstacles = my_body_set.union(set(opponent_body))

        # === Feature Calculations ===
        if self.params.get("use_objective_relative_pos_normalized", True):
            rel_x = (food.x - head.x) / self.grid_w
            rel_y = (food.y - head.y) / self.grid_h
            features.extend([rel_x, rel_y])

        if self.params.get("use_objective_angle_sin_cos", True):
            angle = math.atan2(food.y - head.y, food.x - head.x)
            features.extend([math.sin(angle), math.cos(angle)])

        if self.params.get("use_pathfinding_to_objective_exists", True):
            path_exists = _bfs_path_exists(head, food, all_obstacles, self.grid_w, self.grid_h)
            features.append(1.0 if path_exists else 0.0)

        return np.array(features, dtype=np.float32)

FEATURE_EXTRACTOR_REGISTRY.register("FoodSensor-v1", ObjectiveFeatureExtractor)
