# src/core/base_model_builder.py

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple, Union
import tensorflow as tf


class BaseModelBuilder(ABC):
    """
    Abstract Base Class for model builders.

    A model builder is responsible for constructing a specific type of neural
    network model (e.g., a DQN model, an actor model) from a given
    configuration.

    While the ModelFactory acts as a high-level dispatcher, individual builder
    classes implementing this interface would contain the detailed Keras/TensorFlow
    logic for assembling layers.
    """

    @abstractmethod
    def build_model(self,
                    input_shape: Union[Tuple[int, ...], List[Tuple[int, ...]], Dict[str, Tuple[int, ...]]],
                    output_spec: Dict[str, Any],
                    config: Dict[str, Any]
                   ) -> tf.keras.Model:
        """
        Constructs and returns a Keras model.

        Args:
            input_shape: The shape of the input tensor(s). Can be a single tuple,
                         a list of tuples, or a dictionary of named tuples.
            output_spec: A dictionary defining the required output structure,
                         e.g., {"num_actions": 3, "head_type": "dueling"}.
            config: A dictionary containing the specific hyperparameters and
                    structural choices for building this model.

        Returns:
            A compiled or uncompiled tf.keras.Model instance.
        """
        pass
