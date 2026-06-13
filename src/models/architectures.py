# src/models/architectures.py
from typing import Dict, Any, Optional, List, Union

from .building_blocks import build_mlp_block, build_attention_block, build_cnn_block
from .model_configs import (
    StandardMLPNetworkConfig, AttentionMLPNetworkConfig, DuelingNetworkHeadConfig,
    C51HeadConfig, ActorNetworkConfig, CriticNetworkConfig, MLPBlockConfig,
    QMIXMixerNetworkConfig, DenseLayerConfig
)

import tensorflow as tf
from tensorflow.keras.layers import Dense, Lambda, Reshape, Softmax, Concatenate, Add, Activation, Dot


def _ensure_final_dense_output(
    input_tensor: Any,
    target_units: int,
    target_activation: Optional[str],
    name_prefix: str,
    component_name: str
) -> Any:
    target_units = int(target_units)
    """Ensures the tensor has a final Dense layer if its shape or activation doesn't match the target."""
    is_already_correct = False
    if hasattr(input_tensor, 'node') and hasattr(input_tensor.node, 'layer'):
        layer = input_tensor.node.layer
        if layer.output_shape[-1] == target_units:
            layer_activation_config = layer.get_config().get('activation')
            is_already_correct = (layer_activation_config == tf.keras.activations.serialize(tf.keras.activations.get(target_activation)))

    if not is_already_correct:
        return Dense(target_units, activation=target_activation, name=f"{name_prefix}_{component_name}_final_dense")(input_tensor)
    return input_tensor


def build_q_value_head(
    input_tensor: Any,
    num_actions: int,
    head_mlp_config: MLPBlockConfig,
    name_prefix: str
) -> Any:
    num_actions = int(num_actions)
    if not head_mlp_config.layers:
        q_values = Dense(num_actions, activation=None, name=f"{name_prefix}_q_output")(input_tensor)
    else:
        q_values = build_mlp_block(input_tensor, head_mlp_config, f"{name_prefix}_q_mlp")
        q_values = _ensure_final_dense_output(q_values, num_actions, None, name_prefix, "q_head")
    return q_values


def build_dueling_head(
    input_tensor: Any,
    num_actions: int,
    config: DuelingNetworkHeadConfig,
    name_prefix: str
) -> Any:
    value_stream = build_mlp_block(input_tensor, config.value_stream, f"{name_prefix}_value_mlp")
    value_scalar = _ensure_final_dense_output(value_stream, 1, None, name_prefix, "value_scalar")

    adv_stream = build_mlp_block(input_tensor, config.advantage_stream, f"{name_prefix}_adv_mlp")
    adv_values = _ensure_final_dense_output(adv_stream, num_actions, None, name_prefix, "adv_values")

    mean_advantage = Lambda(lambda a: tf.reduce_mean(a, axis=1, keepdims=True), name=f"{name_prefix}_mean_adv")(adv_values)
    centered_advantage = Add(name=f"{name_prefix}_centered_adv")([adv_values, Lambda(lambda m: -m)(mean_advantage)])
    q_values = Add(name=f"{name_prefix}_dueling_q_values")([value_scalar, centered_advantage])
    return q_values


def build_c51_distribution_head(
    input_tensor: Any,
    num_actions: int,
    num_atoms: int,
    head_mlp_config: MLPBlockConfig,
    name_prefix: str
) -> Any:
    expected_logits = num_actions * num_atoms
    if not head_mlp_config.layers:
        raw_logits = Dense(expected_logits, activation=None, name=f"{name_prefix}_c51_logits")(input_tensor)
    else:
        logits_flat = build_mlp_block(input_tensor, head_mlp_config, f"{name_prefix}_c51_mlp")
        raw_logits = _ensure_final_dense_output(logits_flat, expected_logits, None, name_prefix, "c51_logits")

    reshaped_logits = Reshape((num_actions, num_atoms), name=f"{name_prefix}_c51_logits_reshape")(raw_logits)
    action_value_dist = Softmax(axis=-1, name=f"{name_prefix}_c51_softmax")(reshaped_logits)
    return action_value_dist


def build_generic_feature_network(
    input_tensor: Any,
    output_spec: Dict[str, Any],
    config: StandardMLPNetworkConfig,
    name_prefix: Optional[str] = None
) -> Any:
    prefix = name_prefix if name_prefix is not None else config.builder
    x = input_tensor

    # CRITICAL FIX: The CNN block is now built *before* this function is called for hybrid models.
    # We only build a CNN here if the input is a single image tensor (ndim > 2), not a combined flat vector.
    if config.conv_layers and len(x.shape) > 2:  # Relaxed check: trust tensor shape
        x = build_cnn_block(x, config.conv_layers, f"{prefix}_cnn_body")

    if config.dense_layers and config.dense_layers.layers:
        shared_representation = build_mlp_block(x, config.dense_layers, f"{prefix}_mlp_body")
    else:
        shared_representation = x

    outputs = {}

    if "q_values" in output_spec:
        q_spec = output_spec["q_values"]
        num_actions = q_spec.get("num_actions")
        if num_actions is None: raise ValueError("output_spec for 'q_values' requires 'num_actions'.")
        head_type = q_spec.get("head_type_hint", "standard_q_values")

        if head_type == "dueling_q_values" and config.dueling_head:
            outputs["q_values"] = build_dueling_head(shared_representation, num_actions, config.dueling_head, f"{prefix}_dueling_head")
        elif head_type == "c51_distributional" and config.c51_head:
            num_atoms = q_spec.get("num_atoms")
            if num_atoms is None: raise ValueError("output_spec for C51 head requires 'num_atoms'.")
            outputs["q_values"] = build_c51_distribution_head(shared_representation, num_actions, num_atoms, config.c51_head, f"{prefix}_c51_head")
        else: # "standard_q_values"
            head_config = config.q_head_config if config.q_head_config is not None else MLPBlockConfig()
            outputs["q_values"] = build_q_value_head(shared_representation, num_actions, head_config, f"{prefix}_q_head")

    if "next_state_prediction" in output_spec:
        pred_spec = output_spec["next_state_prediction"]
        feature_vector_size = pred_spec.get("feature_vector_size")
        if feature_vector_size is None: raise ValueError("output_spec for 'next_state_prediction' requires 'feature_vector_size'.")

        decoder_mlp_config = MLPBlockConfig(layers=[
            DenseLayerConfig(units=256, activation="relu"),
            DenseLayerConfig(units=feature_vector_size, activation=None)
        ])

        predicted_next_state = build_mlp_block(shared_representation, decoder_mlp_config, f"{prefix}_decoder_head")
        outputs["next_state_prediction"] = predicted_next_state

    if not outputs:
        raise ValueError("The model must have at least one output head defined in output_spec.")

    return outputs if len(outputs) > 1 else list(outputs.values())[0]


def build_generic_attention_network(
    input_tensor: Any,
    output_spec: Dict[str, Any],
    config: AttentionMLPNetworkConfig,
    name_prefix: Optional[str] = None
) -> Any:
    prefix = name_prefix if name_prefix is not None else config.builder
    x = input_tensor

    if config.pre_attention_config and config.pre_attention_config.layers:
        x = build_mlp_block(x, config.pre_attention_config, f"{prefix}_pre_attn_mlp")

    x = build_attention_block(x, config.attention_block_config, f"{prefix}_attn_block")

    if config.post_attention_config and config.post_attention_config.layers:
        x = build_mlp_block(x, config.post_attention_config, f"{prefix}_post_attn_mlp")

    return build_generic_feature_network(x, output_spec, config, f"{prefix}_body_head")


def build_marl_actor_network(
    local_state_input_tensor: Any,
    output_spec: Dict[str, Any],
    config: ActorNetworkConfig,
    name_prefix: Optional[str] = None
) -> Any:
    prefix = name_prefix if name_prefix is not None else config.builder
    action_size = int(output_spec.get("action_size"))
    if action_size is None: raise ValueError("output_spec for MARL actor requires 'action_size'.")

    if not config.mlp_config.layers:
        action_values = Dense(action_size, activation=config.output_activation, name=f"{prefix}_actor_output")(local_state_input_tensor)
    else:
        action_values = build_mlp_block(local_state_input_tensor, config.mlp_config, prefix)
        action_values = _ensure_final_dense_output(action_values, action_size, config.output_activation, prefix, "actor_final")
    return action_values


def build_marl_critic_network(
    input_tensors_list: List[Any],
    output_spec: Dict[str, Any],
    config: CriticNetworkConfig,
    name_prefix: Optional[str] = None
) -> Any:
    prefix = name_prefix if name_prefix is not None else config.builder

    if not isinstance(input_tensors_list, list) or len(input_tensors_list) != 2:
        raise ValueError("MARL Critic expects a list of two input tensors: [global_state, all_actions].")
    global_state_input, all_actions_input = input_tensors_list

    state_features = global_state_input
    if config.state_processing_mlp_config and config.state_processing_mlp_config.layers:
        state_features = build_mlp_block(global_state_input, config.state_processing_mlp_config, f"{prefix}_state_mlp")

    action_features = all_actions_input
    if config.action_processing_mlp_config and config.action_processing_mlp_config.layers:
        action_features = build_mlp_block(all_actions_input, config.action_processing_mlp_config, f"{prefix}_action_mlp")

    merged_features = Concatenate(name=f'{prefix}_merge')([state_features, action_features])

    if not config.merged_mlp_config.layers:
        q_value = Dense(int(config.output_units), activation=config.output_activation, name=f"{prefix}_q_output")(merged_features)
    else:
        q_value_intermediate = build_mlp_block(merged_features, config.merged_mlp_config, f"{prefix}_merged_mlp")
        q_value = _ensure_final_dense_output(q_value_intermediate, int(config.output_units), config.output_activation, prefix, "q_final")
    return q_value

def build_qmix_mixing_network(
    input_tensors_list: List[Any],
    output_spec: Dict[str, Any],
    config: QMIXMixerNetworkConfig,
    name_prefix: Optional[str] = None
) -> Any:
    prefix = name_prefix if name_prefix is not None else config.builder

    if not isinstance(input_tensors_list, list) or len(input_tensors_list) != 2:
        raise ValueError("QMIX Mixer expects a list of two input tensors: [global_state, agent_q_values].")
    global_state_input, agent_q_values_input = input_tensors_list

    num_agents = agent_q_values_input.shape[-1]
    emb_dim = int(config.mixer_embedding_dim)

    w1_flat = build_mlp_block(global_state_input, config.hypernet_w1_config, f"{prefix}_hyper_w1")
    w1 = Reshape((num_agents, emb_dim), name=f"{prefix}_w1")(w1_flat)

    b1 = build_mlp_block(global_state_input, config.hypernet_b1_config, f"{prefix}_hyper_b1")
    b1 = Reshape((1, emb_dim), name=f"{prefix}_b1")(b1)

    q_vals_reshaped = Reshape((1, num_agents), name=f"{prefix}_q_vals_reshape")(agent_q_values_input)
    w1_abs = Lambda(lambda x: tf.abs(x), name=f"{prefix}_abs_w1")(w1)
    hidden_matmul = Dot(axes=(2, 1), name=f"{prefix}_matmul_1")([q_vals_reshaped, w1_abs])
    hidden = Add(name=f"{prefix}_add_b1")([hidden_matmul, b1])
    hidden = Activation('relu')(hidden)

    w2_flat = build_mlp_block(global_state_input, config.hypernet_w2_config, f"{prefix}_hyper_w2")
    w2 = Reshape((emb_dim, 1), name=f"{prefix}_w2")(w2_flat)

    b2_base = build_mlp_block(global_state_input, config.hypernet_b2_config, f"{prefix}_hyper_b2")
    b2 = Reshape((1, 1), name=f"{prefix}_b2")(b2_base)

    w2_abs = Lambda(lambda x: tf.abs(x), name=f"{prefix}_abs_w2")(w2)
    q_total_matmul = Dot(axes=(2, 1), name=f"{prefix}_matmul_2")([hidden, w2_abs])
    q_total = Add(name=f"{prefix}_add_b2")([q_total_matmul, b2])

    if config.hypernet_final_b_config and config.hypernet_final_b_config.layers:
        v = build_mlp_block(global_state_input, config.hypernet_final_b_config, f"{prefix}_hyper_v")
        v = Reshape((1, 1), name=f"{prefix}_v_reshape")(v)
        q_total = Add(name=f"{prefix}_add_v")([q_total, v])

    return Reshape((), name=f"{prefix}_q_total_out")(q_total)
