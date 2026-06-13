# tests/features/test_extractors.py

import pytest
import numpy as np
from typing import Dict, Any

from src.engine.features.core_grid.extractor import CoreGridFeatureExtractor
from src.engine.rulesets.snake.constants import Point, Direction

@pytest.fixture
def sample_observation() -> Dict[str, Any]:
    # A fixed game state: head at (5,5), moving RIGHT.
    # A body segment is to the left, and a wall is far to the right.
    return {
        "my_head": Point(5, 5),
        "my_direction": Direction.RIGHT,
        "my_body_set": {Point(4, 5)}, # Body is to the relative left
        "opponent_body_deque": set(),
        "food_pos": Point(8, 5) # Food is to the relative front
    }

@pytest.fixture
def env_params() -> Dict[str, Any]:
    return {"grid_w": 10, "grid_h": 10}

def test_core_grid_extractor_shape_and_values(sample_observation, env_params):
    # Default extractor config enables all 3 feature types (danger, direction, wall_raycast)
    config = {"params": {}}
    extractor = CoreGridFeatureExtractor(env_params, {}, config)

    # Expected shape: 3 (danger) + 4 (direction) + 8 (wall raycast) = 15
    assert extractor.get_feature_shape_delta() == 15

    features = extractor.extract(sample_observation, agent_idx=0)
    assert features.shape == (15,)

    # --- Verify Danger Features (Front, Right, Left) ---
    # In this state (moving RIGHT), front is (6,5), right is (5,6), left is (5,4).
    # The body is at (4,5), which is behind, not in a danger zone.
    # No immediate danger.
    danger_features = features[0:3]
    expected_danger = np.array([0.0, 0.0, 0.0])
    np.testing.assert_array_equal(danger_features, expected_danger)

    # --- Verify Direction One-Hot (Up, Down, Left, Right) ---
    direction_features = features[3:7]
    expected_direction = np.array([0.0, 0.0, 0.0, 1.0]) # RIGHT
    np.testing.assert_array_equal(direction_features, expected_direction)
