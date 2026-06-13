# tests/agents/dqn/test_strategies.py

import pytest
import numpy as np
import tensorflow as tf
from unittest.mock import MagicMock

from src.agents.dqn.strategies.train_step_strategy import StandardQTrainStepStrategy
from src.agents.dqn.strategies.target_q_strategy import DoubleDQNTargetQ
from src.agents.dqn.strategies.action_strategy import EpsilonGreedyStrategy
from src.agents.dqn.dqn_config import DQNAgentConfig

@pytest.fixture
def simple_keras_model() -> tf.keras.Model:
    """Creates a simple, deterministic model for testing."""
    model = tf.keras.Sequential([
        tf.keras.layers.Input(shape=(2,)),
        tf.keras.layers.Dense(3, kernel_initializer='ones', use_bias=False)
    ])
    return model

def test_ddqn_loss_calculation(simple_keras_model: tf.keras.Model):
    model = simple_keras_model
    target_model = tf.keras.models.clone_model(model)
    target_model.set_weights(model.get_weights())

    agent_config = DQNAgentConfig(gamma=0.99, n_step=1)
    target_q_strategy = DoubleDQNTargetQ()
    train_strategy = StandardQTrainStepStrategy(agent_config, target_q_strategy)

    # A single, simple experience
    state = np.ones((1, 2), dtype=np.float32)
    action = np.array([1], dtype=np.int32)
    reward = np.array([10.0], dtype=np.float32)
    next_state = np.ones((1, 2), dtype=np.float32) * 2
    done = np.array([0.0], dtype=np.float32)
    weights = np.array([1.0], dtype=np.float32)

    batch = {
        "states": tf.constant(state), "actions": tf.constant(action),
        "rewards": tf.constant(reward), "next_states": tf.constant(next_state),
        "dones": tf.constant(done), "weights": tf.constant(weights)
    }

    # Manual calculation of the expected loss
    q_next_main = model(next_state)      # Input [2,2], weights are 1 -> Output [4,4,4]
    best_next_action = tf.argmax(q_next_main, axis=1)[0] # -> 0

    q_next_target = target_model(next_state) # -> [4,4,4]
    target_q_for_action = q_next_target[0, best_next_action] # -> 4.0

    td_target = reward[0] + agent_config.gamma * target_q_for_action * (1.0 - done[0])
    # td_target = 10.0 + 0.99 * 4.0 * 1.0 = 13.96

    q_pred_all = model(state) # Input [1,1], weights are 1 -> Output [2,2,2]
    q_pred_for_action = q_pred_all[0, action[0]] # -> 2.0

    # Huber loss (delta=1.0) for |13.96 - 2.0| = 11.96. Since delta > 1, loss is |x| - 0.5*delta^2
    # This is incorrect, for |y-y'|>d, it's d*|y-y'| - 0.5*d^2. For TF default d=1, it is |y-y'|-0.5
    expected_loss_val = 11.96 - 0.5

    # Execute the TensorFlow function
    loss, td_errors = train_strategy.execute(model, target_model, MagicMock(), batch)

    assert loss.numpy() == pytest.approx(expected_loss_val)
    assert td_errors.numpy()[0] == pytest.approx(11.96)

def test_epsilon_greedy_greedy_mode():
    strategy = EpsilonGreedyStrategy()
    strategy.epsilon = 0.0 # Force greedy behavior

    mock_model = MagicMock()
    mock_model.return_value = tf.constant([[10.0, 50.0, 20.0]])

    chosen_action = strategy.choose(mock_model, np.zeros((1,4)), action_size=3, explore=True)
    assert chosen_action == 1 # Must choose the action with the highest Q-value

def test_epsilon_greedy_exploratory_mode():
    strategy = EpsilonGreedyStrategy()
    strategy.epsilon = 1.0 # Force random behavior

    mock_model = MagicMock()
    mock_model.return_value = tf.constant([[10.0, 50.0, 20.0]])

    actions = [strategy.choose(mock_model, np.zeros((1,4)), action_size=3, explore=True) for _ in range(1000)]

    # Assert that the agent didn't just pick the greedy action every time
    assert len(set(actions)) > 1
    assert set(actions) == {0, 1, 2}
