# tests/training/test_metrics_manager.py

import pytest
import numpy as np
from typing import Dict, Any

from src.training.metrics_manager import TrainingMetricsManager
from src.training.trainer_configs import TrainerConfig, ReplayBufferConfig

@pytest.fixture
def trainer_config() -> TrainerConfig:
    # A minimal config to instantiate the metrics manager
    return TrainerConfig(
        replay_buffer=ReplayBufferConfig(type="uniform", size=1000),
        num_episodes=1000,
        batch_size=32,
        train_frequency_steps=1,
        min_buffer_for_training=100,
        metric_moving_avg_window=100  # Default window size
    )

@pytest.fixture
def metrics_manager(trainer_config: TrainerConfig) -> TrainingMetricsManager:
    return TrainingMetricsManager(trainer_config=trainer_config, is_marl=False, num_agents=1)

def test_initialization(metrics_manager: TrainingMetricsManager):
    assert not metrics_manager.all_episode_summaries
    assert len(metrics_manager.scores_agent0_deque) == 0
    assert metrics_manager.session_best_score_agent0 == -np.inf
    assert not metrics_manager.new_high_score_achieved_this_ep

def test_single_episode_processing(metrics_manager: TrainingMetricsManager):
    summary = {
        "episode_num_trainer": 1,
        "score": 10.0,
        "steps": 150,
        "avg_loss": 0.5,
        "termination_reason": "collision"
    }
    metrics_manager.process_episode_summary(summary, duration=1.0)

    assert len(metrics_manager.all_episode_summaries) == 1
    assert list(metrics_manager.scores_agent0_deque) == [10.0]
    assert metrics_manager.session_best_score_agent0 == 10.0
    assert metrics_manager.new_high_score_achieved_this_ep

def test_moving_average_and_capacity(trainer_config: TrainerConfig):
    # Use a smaller window for easier testing
    trainer_config.metric_moving_avg_window = 5
    manager = TrainingMetricsManager(trainer_config, is_marl=False, num_agents=1)

    # Process 10 episodes
    for i in range(10):
        manager.process_episode_summary({"score": float(i)}, duration=1.0)

    # The deque should only hold the last 5 scores (5, 6, 7, 8, 9)
    assert len(manager.scores_agent0_deque) == 5
    assert list(manager.scores_agent0_deque) == [5.0, 6.0, 7.0, 8.0, 9.0]

    # The calculated average should be based only on the elements in the deque
    payload = manager.build_metric_payload({"episode_num_trainer": 10, "score": 9.0}, target_total_episodes=20)
    assert payload['avg_score_100'] == pytest.approx(np.mean([5, 6, 7, 8, 9]))
