import tensorflow as tf
from typing import Dict, Any, Tuple, List, Union
import logging

from src.core.component_registry import MODEL_REGISTRY

from .architectures import (
    build_generic_feature_network,
    build_marl_actor_network,
    build_marl_critic_network,
    build_qmix_mixing_network,
    build_cnn_block
)
from .model_configs import (
    StandardMLPNetworkConfig,
    ActorNetworkConfig,
    CriticNetworkConfig,
    QMIXMixerNetworkConfig
)
from .attention_mlp_model import build_attention

logger = logging.getLogger(__name__)

def build_feedforward_model(
    input_shape: Union[Tuple[int, ...], Dict[str, Tuple[int, ...]]],
    output_spec: Dict[str, Any],
    architecture_config: Dict[str, Any]
) -> Tuple[tf.keras.Model, List, List, List]:
    # Auto-detect image inputs to prevent silent fallbacks to flattened MLPs
    if not isinstance(input_shape, dict) and len(input_shape) > 1:
        architecture_config['feature_input_type'] = 'image'

    config = StandardMLPNetworkConfig(**architecture_config)

    if isinstance(input_shape, dict):
        if "image_input" not in input_shape or "vector_input" not in input_shape:
            raise ValueError("Hybrid model requires 'image_input' and 'vector_input' in shape dict.")

        image_input = tf.keras.Input(shape=input_shape["image_input"], name="image_input")
        vector_input = tf.keras.Input(shape=input_shape["vector_input"], name="vector_input")
        inputs = {"image_input": image_input, "vector_input": vector_input}

        cnn_features = build_cnn_block(image_input, config.conv_layers, f"{config.builder}_cnn_body")
        combined_features = tf.keras.layers.Concatenate()([cnn_features, vector_input])
        network_output = build_generic_feature_network(combined_features, output_spec, config)
    else:
        inputs = tf.keras.Input(shape=input_shape, name="state_input")
        network_output = build_generic_feature_network(inputs, output_spec, config)

    model = tf.keras.Model(inputs=inputs, outputs=network_output, name=config.builder)

    model.summary(line_length=130, print_fn=logger.info)

    return model, [], model.trainable_variables, []

def build_marl_actor_model(input_shape, output_spec, architecture_config):
    inputs = tf.keras.Input(shape=input_shape, name="local_state_input")
    config = ActorNetworkConfig(**architecture_config)
    network_output = build_marl_actor_network(inputs, output_spec, config)
    model = tf.keras.Model(inputs=inputs, outputs=network_output, name=config.builder)
    return model, [], model.trainable_variables, []

def build_marl_critic_model(input_shape, output_spec, architecture_config):
    input_global_state = tf.keras.Input(shape=input_shape[0], name="global_state_input")
    input_all_actions = tf.keras.Input(shape=input_shape[1], name="all_actions_input")
    inputs = [input_global_state, input_all_actions]
    config = CriticNetworkConfig(**architecture_config)
    network_output = build_marl_critic_network(inputs, output_spec, config)
    model = tf.keras.Model(inputs=inputs, outputs=network_output, name=config.builder)
    return model, [], model.trainable_variables, []

def build_qmix_model(input_shape, output_spec, architecture_config):
    input_global_state = tf.keras.Input(shape=input_shape[0], name="global_state_input")
    input_agent_qs = tf.keras.Input(shape=input_shape[1], name="agent_q_values_input")
    inputs = [input_global_state, input_agent_qs]
    config = QMIXMixerNetworkConfig(**architecture_config)
    network_output = build_qmix_mixing_network(inputs, output_spec, config)
    model = tf.keras.Model(inputs=inputs, outputs=network_output, name=config.builder)
    return model, [], model.trainable_variables, []

MODEL_REGISTRY.register("feedforward", build_feedforward_model, {"features": ["dueling", "noisy", "c51"]})
MODEL_REGISTRY.register("attention", build_attention, {"features": ["dueling", "attention"]})
MODEL_REGISTRY.register("marl_actor", build_marl_actor_model, {"features": ["noisy"]})
MODEL_REGISTRY.register("marl_critic", build_marl_critic_model, {"features": []})
MODEL_REGISTRY.register("qmix", build_qmix_model, {"features": []})
