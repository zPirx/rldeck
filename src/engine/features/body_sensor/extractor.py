# src/engine/features/snake_body/extractor.py

import numpy as np
import math
from typing import Dict, Any, List, Callable, Tuple, Optional
from collections import deque

from src.core.base_feature_extractor import BaseFeatureExtractor
from src.core.component_registry import FEATURE_EXTRACTOR_REGISTRY
from src.engine.rulesets.snake.constants import Point, Direction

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
            if nxt == target: return True
            if 0 <= nxt.x < gw and 0 <= nxt.y < gh and nxt not in occupied and nxt not in visited:
                visited.add(nxt)
                q.append(nxt)
    return False

def _bfs_available_space(start: Point, occupied: set, gw: int, gh: int) -> int:
    if not (0 <= start.x < gw and 0 <= start.y < gh) or start in occupied:
        return 0
    q, visited = deque([start]), {start}
    count = 0
    while q:
        curr = q.popleft()
        count += 1
        for dx, dy in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            nxt = Point(curr.x + dx, curr.y + dy)
            if 0 <= nxt.x < gw and 0 <= nxt.y < gh and nxt not in occupied and nxt not in visited:
                visited.add(nxt)
                q.append(nxt)
    return count

class SnakeBodyFeatureExtractor(BaseFeatureExtractor):
    def __init__(self, env_params: Dict, ruleset_params: Dict, config: Dict):
        super().__init__(env_params, ruleset_params, config)
        self._registry_name = "BodySensor-v1"
        self.params = self.config.get("params", {})
        self.grid_w = self.env_params.get("grid_w", 10)
        self.grid_h = self.env_params.get("grid_h", 10)
        self._feature_size = self._calculate_feature_size()
        self._relative_8_way_base_deltas = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]

    def get_feature_shape_delta(self) -> int:
        return self._feature_size

    def _calculate_feature_size(self) -> int:
        size = 0
        if self.params.get("use_tail_distance_normalized", True): size += 1
        if self.params.get("use_body_awareness_immediate", True): size += 3
        if self.params.get("use_snake_length_normalized", True): size += 1
        if self.params.get("use_steps_since_food_normalized", True): size += 1
        if self.params.get("use_body_raycast_8_way_normalized", True): size += 8
        if self.params.get("use_available_space_norm", True): size += 3
        if self.params.get("use_pathfinding_to_tail_exists", False): size += 1
        return size

    def extract(self, obs: Dict[str, Any], agent_idx: int) -> np.ndarray:
        features = []
        head: Point = obs["my_head"]
        body_deque: deque[Point] = obs["my_body_deque"]
        direction: Direction = obs["my_direction"]
        tail = body_deque[-1]
        body_set_without_head = set(list(body_deque)[1:])

        all_obstacles = body_set_without_head.union({Point(x, y) for x in [-1, self.grid_w] for y in range(self.grid_h)}).union({Point(x, y) for y in [-1, self.grid_h] for x in range(self.grid_w)})
        if obs.get("opponent_body_deque"):
            all_obstacles.update(obs["opponent_body_deque"])

        if self.params.get("use_tail_distance_normalized", True):
            dist = (abs(head.x - tail.x) + abs(head.y - tail.y)) / (self.grid_w + self.grid_h)
            features.append(dist)
        if self.params.get("use_body_awareness_immediate", True):
            dirs_map = {
                Direction.UP: [Point(head.x, head.y - 1), Point(head.x + 1, head.y), Point(head.x - 1, head.y)],
                Direction.DOWN: [Point(head.x, head.y + 1), Point(head.x - 1, head.y), Point(head.x + 1, head.y)],
                Direction.LEFT: [Point(head.x - 1, head.y), Point(head.x, head.y - 1), Point(head.x, head.y + 1)],
                Direction.RIGHT: [Point(head.x + 1, head.y), Point(head.x, head.y + 1), Point(head.x, head.y - 1)],
            }
            pts_to_check = dirs_map[direction]
            features.extend([1.0 if pt in body_set_without_head else 0.0 for pt in pts_to_check])
        if self.params.get("use_snake_length_normalized", True):
            features.append(len(body_deque) / (self.grid_w * self.grid_h))
        if self.params.get("use_steps_since_food_normalized", True):
            max_steps = obs.get("max_steps_without_food_config", self.grid_w * self.grid_h)
            features.append(obs.get("my_steps_since_food", 0) / max_steps)
        if self.params.get("use_body_raycast_8_way_normalized", True):
            for dx, dy in self._relative_8_way_base_deltas:
                dist = 1
                current_pos = Point(head.x + dx, head.y + dy)
                while 0 <= current_pos.x < self.grid_w and 0 <= current_pos.y < self.grid_h:
                    if current_pos in body_set_without_head: break
                    dist += 1
                    current_pos = Point(current_pos.x + dx, current_pos.y + dy)
                features.append(1.0 / dist)
        if self.params.get("use_available_space_norm", True):
            total_area = self.grid_w * self.grid_h
            obstacles_for_space_check = all_obstacles - {tail}
            for action in [0, 1, 2]:
                next_dir = direction
                if action == 1: next_dir = {Direction.UP: Direction.RIGHT, Direction.RIGHT: Direction.DOWN, Direction.DOWN: Direction.LEFT, Direction.LEFT: Direction.UP}[direction]
                elif action == 2: next_dir = {Direction.UP: Direction.LEFT, Direction.LEFT: Direction.DOWN, Direction.DOWN: Direction.RIGHT, Direction.RIGHT: Direction.UP}[direction]
                dx, dy = {Direction.UP: (0, -1), Direction.DOWN: (0, 1), Direction.LEFT: (-1, 0), Direction.RIGHT: (1, 0)}[next_dir]
                next_head = Point(head.x + dx, head.y + dy)
                space = _bfs_available_space(next_head, obstacles_for_space_check, self.grid_w, self.grid_h)
                features.append(space / total_area)

        if self.params.get("use_pathfinding_to_tail_exists", False):
            obstacles_for_tail_path = all_obstacles - {tail}
            path_exists = _bfs_path_exists(head, tail, obstacles_for_tail_path, self.grid_w, self.grid_h)
            features.append(1.0 if path_exists else 0.0)

        return np.array(features, dtype=np.float32)

FEATURE_EXTRACTOR_REGISTRY.register("BodySensor-v1", SnakeBodyFeatureExtractor)
