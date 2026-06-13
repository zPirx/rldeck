# tests/core/test_replay_buffer.py

import pytest
import numpy as np

from src.core.replay_buffer import ReplayBuffer, PrioritizedReplayBuffer

@pytest.fixture
def sample_experience():
    state = np.array([1, 2, 3, 4], dtype=np.float32)
    next_state = np.array([5, 6, 7, 8], dtype=np.float32)
    return (state, 1, 10.0, next_state, False)

@pytest.fixture
def state_shape():
    return (4,)

def test_replay_buffer_initialization(state_shape):
    buffer = ReplayBuffer(buffer_size=100, state_shape=state_shape)
    assert buffer.capacity == 100
    assert len(buffer) == 0

def test_replay_buffer_add_and_len(sample_experience, state_shape):
    buffer = ReplayBuffer(buffer_size=10, state_shape=state_shape)
    buffer.add(*sample_experience)
    assert len(buffer) == 1
    buffer.add(*sample_experience)
    assert len(buffer) == 2

def test_replay_buffer_capacity(sample_experience, state_shape):
    buffer = ReplayBuffer(buffer_size=5, state_shape=state_shape)
    for i in range(10):
        buffer.add(sample_experience[0], i, *sample_experience[2:])

    assert len(buffer) == 5
    # Directly check the contents of the buffer's internal array.
    # Since it's a circular buffer filled with actions 0-9, the last 5 are expected.
    actions_in_buffer = sorted(list(buffer.actions.astype(int)))
    assert actions_in_buffer == [5, 6, 7, 8, 9]

def test_replay_buffer_sample(sample_experience, state_shape):
    buffer = ReplayBuffer(buffer_size=100, state_shape=state_shape)
    for _ in range(50):
        buffer.add(*sample_experience)

    sample = buffer.sample(batch_size=32)
    assert sample is not None
    assert sample["states"].shape == (32, 4)
    assert np.all(sample["weights"] == 1.0)

def test_replay_buffer_sample_less_than_batch_size(sample_experience, state_shape):
    buffer = ReplayBuffer(buffer_size=100, state_shape=state_shape)
    for _ in range(10):
        buffer.add(*sample_experience)

    sample = buffer.sample(batch_size=32)
    assert sample is not None
    assert len(sample["states"]) == 10

def test_replay_buffer_sample_from_empty(state_shape):
    buffer = ReplayBuffer(buffer_size=100, state_shape=state_shape)
    assert buffer.sample(batch_size=32) is None

def test_per_initialization(state_shape):
    buffer = PrioritizedReplayBuffer(buffer_size=100, state_shape=state_shape, alpha=0.6)
    assert buffer.capacity == 100
    assert len(buffer) == 0
    assert buffer.tree.total_priority() == 0.0

def test_per_add(sample_experience, state_shape):
    buffer = PrioritizedReplayBuffer(buffer_size=10, state_shape=state_shape)
    buffer.add(*sample_experience)
    assert len(buffer) == 1
    assert buffer.tree.total_priority() == pytest.approx(1.0 ** buffer.alpha)
    buffer.add(*sample_experience)
    assert len(buffer) == 2
    assert buffer.tree.total_priority() == pytest.approx(2 * (1.0 ** buffer.alpha))

def test_per_sample(sample_experience, state_shape):
    buffer = PrioritizedReplayBuffer(buffer_size=100, state_shape=state_shape)
    for _ in range(50):
        buffer.add(*sample_experience)

    sample = buffer.sample(batch_size=32)
    assert sample is not None
    assert sample["states"].shape == (32, 4)
    assert np.all(sample["weights"] >= 0) and np.all(sample["weights"] <= 1.0)

def test_per_update_priorities(state_shape):
    buffer = PrioritizedReplayBuffer(buffer_size=10, state_shape=state_shape, alpha=1.0)
    buffer.add(np.array([1,1,1,1]), 0, 1, np.array([1,1,1,1]), False)
    buffer.add(np.array([2,2,2,2]), 1, 1, np.array([2,2,2,2]), False)
    assert buffer.tree.total_priority() == pytest.approx(2.0)

    sample = buffer.sample(batch_size=2)
    assert sample is not None
    indices = sample["indices"]
    td_errors = np.array([0.1, 5.0])
    buffer.update_priorities(indices, td_errors)
    expected_new_prio = ((0.1 + buffer.priority_epsilon)**1.0) + ((5.0 + buffer.priority_epsilon)**1.0)
    assert buffer.tree.total_priority() == pytest.approx(expected_new_prio)

def test_per_beta_annealing(sample_experience, state_shape):
    buffer = PrioritizedReplayBuffer(buffer_size=100, state_shape=state_shape, beta_start=0.4, beta_increment_per_sampling=0.001)
    assert buffer.beta == 0.4
    for _ in range(10):
        buffer.add(*sample_experience)
    buffer.sample(batch_size=5)
    assert buffer.beta == pytest.approx(0.401)
    for _ in range(1000):
        buffer.sample(batch_size=5)
    assert buffer.beta == 1.0
