# src/agents/dqn/strategies/action_strategy.py
from abc import ABC, abstractmethod
import tensorflow as tf
import numpy as np
import random
from typing import Optional, Dict, Any, Union

class ActionChoosingStrategy(ABC):
    """
    Abstract Base Class for defining how an agent chooses an action
    based on model output.
    """
    def __init__(self, z_atoms: Optional[tf.Tensor] = None):
        self.z_atoms = z_atoms

    @abstractmethod
    def choose(
        self,
        model: tf.keras.Model,
        state_features: Union[np.ndarray, Dict[str, np.ndarray]],
        action_size: int,
        explore: bool = True
    ) -> int:
        """Selects an action based on the model and current state."""
        pass

    def _get_q_values_from_model_output(self, model_output: Union[tf.Tensor, Dict[str, tf.Tensor]]) -> tf.Tensor:
        """
        Extracts and computes Q-values from the raw model output, handling
        both standard and distributional formats, as well as multi-head dictionaries.
        """
        # Step 1: Extract the primary Q-value/distribution tensor from a potential dictionary output.
        q_tensor = model_output.get("q_values") if isinstance(model_output, dict) else model_output
        q_tensor = tf.cast(q_tensor, tf.float32)

        # Step 2: If the output is distributional, compute the expected Q-values.
        if self.z_atoms is not None and len(q_tensor.shape) == 3:
            return tf.reduce_sum(q_tensor * self.z_atoms, axis=2)

        return q_tensor

    def set_exploration_active(self, active: bool):
        """Enable or disable exploration behavior."""
        pass

    def reset(self):
        """Reset any per-episode state."""
        pass

    def get_state(self) -> Dict[str, Any]:
        """Get the strategy's current state for checkpointing."""
        return {}

    def set_state(self, state: Dict[str, Any]):
        """Load the strategy's state from a checkpoint."""
        pass

class EpsilonGreedyStrategy(ActionChoosingStrategy):
    def __init__(
        self,
        epsilon_start: float = 1.0,
        epsilon_end: float = 0.01,
        epsilon_decay_rate: float = 0.995,
        z_atoms: Optional[tf.Tensor] = None
    ):
        super().__init__(z_atoms=z_atoms)
        self.epsilon = epsilon_start
        self.epsilon_start = epsilon_start
        self.epsilon_end = epsilon_end
        self.epsilon_decay_rate = epsilon_decay_rate

    def choose(
        self,
        model: tf.keras.Model,
        state_features: Union[np.ndarray, Dict[str, np.ndarray]],
        action_size: int,
        explore: bool = True
    ) -> int:
        if explore and random.random() < self.epsilon:
            return random.randrange(action_size)

        # CRITICAL FIX: Handle both dict (hybrid) and single tensor inputs
        if isinstance(state_features, dict):
            state_tensor = {key: tf.convert_to_tensor(value[None, ...], dtype=tf.float32) for key, value in state_features.items()}
        else:
            state_tensor = tf.convert_to_tensor(state_features[None, ...], dtype=tf.float32)

        model_output = model(state_tensor, training=True)
        q_values = self._get_q_values_from_model_output(model_output)
        return tf.argmax(q_values[0]).numpy().item()

    def set_exploration_active(self, active: bool):
        self.epsilon = self.epsilon_start if active else 0.0

    def _decay_epsilon(self):
        self.epsilon = max(self.epsilon_end, self.epsilon * self.epsilon_decay_rate)

    def reset(self):
        self._decay_epsilon()

    def get_state(self) -> Dict[str, Any]:
        return {"epsilon": self.epsilon}

    def set_state(self, state: Dict[str, Any]):
        self.epsilon = state.get("epsilon", self.epsilon_start)

class NoisyNetsStrategy(ActionChoosingStrategy):
    def __init__(self, z_atoms: Optional[tf.Tensor] = None):
        super().__init__(z_atoms=z_atoms)

    def choose(
        self,
        model: tf.keras.Model,
        state_features: Union[np.ndarray, Dict[str, np.ndarray]],
        action_size: int,
        explore: bool = True
    ) -> int:
        # NoisyNets exploration is inherent in the model weights, so 'explore' flag is ignored.

        # CRITICAL FIX: Handle both dict (hybrid) and single tensor inputs
        if isinstance(state_features, dict):
            state_tensor = {key: tf.convert_to_tensor(value[None, ...], dtype=tf.float32) for key, value in state_features.items()}
        else:
            state_tensor = tf.convert_to_tensor(state_features[None, ...], dtype=tf.float32)

        model_output = model(state_tensor, training=True)
        q_values = self._get_q_values_from_model_output(model_output)
        return tf.argmax(q_values[0]).numpy().item()
