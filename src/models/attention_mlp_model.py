# src/models/attention_model.py
import tensorflow as tf
from typing import Dict, Any, List, Tuple
from .architectures import build_generic_feature_network
from .model_configs import AttentionMLPNetworkConfig


class FeatureGroupAttention(tf.keras.layers.Layer):
    """
    Learns to assign a dynamic, context-dependent weight to each feature group.
    Uses softmax activation to create a true probability distribution, forcing
    the model to learn the relative importance of each feature group.
    """
    def __init__(self, feature_groups: List[Dict[str, Any]], **kwargs):
        super().__init__(**kwargs)
        self.feature_groups = feature_groups
        self.num_groups = len(feature_groups)

        # Attention network with better architecture for stability
        self.attention_net = tf.keras.Sequential([
            tf.keras.layers.Dense(128, activation='relu', name='attention_hidden_1',
                                kernel_initializer='glorot_uniform',
                                kernel_regularizer=tf.keras.regularizers.l2(1e-5)),
            tf.keras.layers.Dense(64, activation='relu', name='attention_hidden_2',
                                kernel_initializer='glorot_uniform',
                                kernel_regularizer=tf.keras.regularizers.l2(1e-5)),
            tf.keras.layers.LayerNormalization(),
            tf.keras.layers.Dense(self.num_groups, activation='softmax',
                                name='attention_weights',
                                kernel_initializer='glorot_uniform')
        ], name='attention_scoring_net')

    def call(self, inputs, training=None):
        """
        Apply learned attention weights to feature groups.
        """
        attention_weights = self.attention_net(inputs, training=training)

        group_features = [
            inputs[:, group['start']:group['end']]
            for group in self.feature_groups
        ]

        weighted_groups = [
            group_feat * tf.expand_dims(attention_weights[:, i], axis=-1)
            for i, group_feat in enumerate(group_features)
        ]

        output = tf.concat(weighted_groups, axis=-1)
        return output

    def get_config(self):
        config = super().get_config()
        config.update({"feature_groups": self.feature_groups})
        return config


class FixedFeatureScaling(tf.keras.layers.Layer):
    """
    Applies fixed scaling to feature groups (V4's empirical weights).
    """
    def __init__(self, feature_groups: List[Dict[str, Any]], **kwargs):
        super().__init__(**kwargs)
        self.feature_groups = feature_groups
        default_scales = {
            'CoreGrid-v1': 0.2, 'SnakeBody-v1': 1.5, 'Objective-v1': 1.0
        }
        self.scales = [default_scales.get(group['name'], 1.0) for group in self.feature_groups]

    def call(self, inputs):
        scaled_groups = []
        for i, group in enumerate(self.feature_groups):
            start, end = group['start'], group['end']
            group_features = inputs[:, start:end]
            scale = self.scales[i]
            scaled_features = group_features * scale
            scaled_groups.append(scaled_features)
        return tf.concat(scaled_groups, axis=-1)

    def get_config(self):
        config = super().get_config()
        config.update({"feature_groups": self.feature_groups})
        return config


def build_attention(
    input_shape: Tuple[int, ...],
    output_spec: Dict[str, Any],
    architecture_config: Dict[str, Any]
) -> Tuple[tf.keras.Model, List[tf.keras.layers.Layer], List[tf.Variable], List[tf.Variable]]:
    """
    Builds an MLP with an optional learned attention mechanism.

    CRITICAL FIX: This function now returns a 4-tuple, explicitly separating
    main_network_vars and attention_vars to eliminate ambiguity for the agent.

    Returns:
        - model: The complete Keras model.
        - attention_layers: List of attention layer instances.
        - main_network_vars: List of variables for the main network.
        - attention_vars: List of variables for the attention mechanism.
    """
    config = AttentionMLPNetworkConfig(**architecture_config)
    inputs = tf.keras.Input(shape=input_shape, name="state_input")

    attention_layers = []
    if config.use_attention and config.feature_groups:
        attention_layer = FeatureGroupAttention(config.feature_groups, name="feature_attention")
        processed_features = attention_layer(inputs)
        attention_layers.append(attention_layer)
    elif config.feature_groups:
        scaling_layer = FixedFeatureScaling(config.feature_groups, name="fixed_scaling")
        processed_features = scaling_layer(inputs)
    else:
        processed_features = inputs

    body_and_head_config = config.model_copy()
    body_and_head_config.dense_layers = config.post_attention_config
    q_values = build_generic_feature_network(processed_features, output_spec, body_and_head_config)

    model = tf.keras.Model(inputs=inputs, outputs=q_values, name=config.builder)

    # Force variable creation before separation.
    dummy_input = tf.zeros((1, *input_shape))
    _ = model(dummy_input)

    main_network_vars = []
    attention_vars = []
    if attention_layers:
        attention_var_names = set(var.name for layer in attention_layers for var in layer.trainable_variables)
        for var in model.trainable_variables:
            if var.name in attention_var_names:
                attention_vars.append(var)
            else:
                main_network_vars.append(var)
    else:
        main_network_vars = model.trainable_variables

    # FIX: Return the explicitly separated variable lists.
    return model, attention_layers, main_network_vars, attention_vars
