import numpy as np
from typing import Dict, Any, Tuple

from src.core.base_feature_extractor import BaseFeatureExtractor
from src.core.component_registry import FEATURE_EXTRACTOR_REGISTRY
from src.engine.rulesets.snake.constants import Point

class GridAsImageExtractor(BaseFeatureExtractor):
    """
    Converts the raw game state into a multi-channel 2D grid representation.
    Includes advanced features like Fading Bodies and CoordConv.
    """
    def __init__(self, env_params: Dict, ruleset_params: Dict, config: Dict):
        super().__init__(env_params, ruleset_params, config)
        self._registry_name = "GridImage-v1"
        self.params = self.config.get("params", {})
        self.grid_w = self.env_params.get("grid_w", 10)
        self.grid_h = self.env_params.get("grid_h", 10)
        self.is_marl = self.env_params.get("num_agents", 1) > 1

        self.use_fading_body = self.params.get("use_fading_body", True)
        self.use_coord_conv = self.params.get("use_coord_conv", True)

        self.num_channels = 5 if self.is_marl else 3

        if self.use_coord_conv:
            self.num_channels += 2 # +1 for X, +1 for Y

        self._feature_shape = (self.grid_h, self.grid_w, self.num_channels)

    def get_feature_shape(self) -> tuple:
        return self._feature_shape

    def get_feature_shape_delta(self) -> int:
        return np.prod(self._feature_shape)

    def extract(self, obs: Dict, agent_idx: int) -> np.ndarray:
        grid = np.zeros(self._feature_shape, dtype=np.float32)

        # Channel 0: Our Head
        my_head: Point = obs.get("my_head")
        if my_head and 0 <= my_head.y < self.grid_h and 0 <= my_head.x < self.grid_w:
            grid[my_head.y, my_head.x, 0] = 1.0

        # Channel 1: Our Body (Fading or Solid)
        my_body = list(obs.get("my_body_deque",[]))
        total_len = len(my_body)
        for idx, segment in enumerate(my_body[1:]):
            if 0 <= segment.y < self.grid_h and 0 <= segment.x < self.grid_w:
                if self.use_fading_body and total_len > 2:
                    # Fade from 1.0 (neck) down to 0.1 (tip of tail)
                    val = 1.0 - (idx / (total_len - 2)) * 0.9
                else:
                    val = 1.0
                grid[segment.y, segment.x, 1] = max(0.1, val)

        # Channel 2: Food
        food: Point = obs.get("food_pos")
        if food and 0 <= food.y < self.grid_h and 0 <= food.x < self.grid_w:
            grid[food.y, food.x, 2] = 1.0

        current_channel = 3

        if self.is_marl:
            # Channel 3: Opponent Head
            opp_head: Point = obs.get("opponent_head")
            if opp_head and 0 <= opp_head.y < self.grid_h and 0 <= opp_head.x < self.grid_w:
                grid[opp_head.y, opp_head.x, current_channel] = 1.0
            current_channel += 1

            # Channel 4: Opponent Body
            opp_body = list(obs.get("opponent_body_deque",[]))
            total_opp_len = len(opp_body)
            for idx, segment in enumerate(opp_body[1:]):
                if 0 <= segment.y < self.grid_h and 0 <= segment.x < self.grid_w:
                    if self.use_fading_body and total_opp_len > 2:
                        val = 1.0 - (idx / (total_opp_len - 2)) * 0.9
                    else:
                        val = 1.0
                    grid[segment.y, segment.x, current_channel] = max(0.1, val)
            current_channel += 1

        # CoordConv Channels
        if self.use_coord_conv:
            y_coords, x_coords = np.mgrid[0:self.grid_h, 0:self.grid_w]
            # Normalize to[-1.0, 1.0]
            x_norm = (x_coords / (self.grid_w - 1)) * 2 - 1.0
            y_norm = (y_coords / (self.grid_h - 1)) * 2 - 1.0

            grid[:, :, current_channel] = x_norm
            grid[:, :, current_channel + 1] = y_norm

        return grid

FEATURE_EXTRACTOR_REGISTRY.register("GridImage-v1", GridAsImageExtractor)
