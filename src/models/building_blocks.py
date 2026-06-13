# src/models/building_blocks.py
import numpy as np
from typing import List, Tuple, Optional, Union, Callable, Any

import tensorflow as tf
from tensorflow.keras.layers import (
    Layer, Dense, MultiHeadAttention,
    LayerNormalization, Add, Flatten,
    Reshape, Conv2D, BatchNormalization,
    Activation
)
from tensorflow.keras import (
    initializers, regularizers, constraints
)

from .model_configs import (
    DenseLayerConfig, MLPBlockConfig, AttentionBlockConfig,
    ConvLayerConfig, CNNBlockConfig, NormalizationConfig, ResidualBlockConfig
)

class NoisyDense(Layer):
    """
    A Noisy Net layer implementation as a Keras Layer.
    """
    def __init__(self,
                 units: int,
                 activation: Optional[Union[str, Callable]] = None,
                 sigma_initializer_value: float = 0.5,
                 use_bias: bool = True,
                 kernel_initializer: Union[str, Any] = 'glorot_uniform',
                 bias_initializer: Union[str, Any] = 'zeros',
                 kernel_regularizer: Optional[Union[str, Any]] = None,
                 bias_regularizer: Optional[Union[str, Any]] = None,
                 activity_regularizer: Optional[Union[str, Any]] = None,
                 kernel_constraint: Optional[Union[str, Any]] = None,
                 bias_constraint: Optional[Union[str, Any]] = None,
                 **kwargs):
        super().__init__(activity_regularizer=activity_regularizer, **kwargs)
        self.units = units
        self.activation_fn = tf.keras.activations.get(activation)
        self.sigma_initializer_value = sigma_initializer_value
        self.use_bias = use_bias
        # Function to generate noise factor for weights
        self.f_noise = lambda x: tf.multiply(tf.sign(x), tf.sqrt(tf.abs(x)))

        # Store initializers/regularizers as Keras objects
        self.kernel_initializer_internal = initializers.get(kernel_initializer)
        self.bias_initializer_internal = initializers.get(bias_initializer)
        self.kernel_regularizer_internal = regularizers.get(kernel_regularizer)
        self.bias_regularizer_internal = regularizers.get(bias_regularizer)

        # CRITICAL FIX: Add the missing activity regularizer initialization
        self.activity_regularizer_internal = regularizers.get(activity_regularizer)

        self.kernel_constraint_internal = constraints.get(kernel_constraint)
        self.bias_constraint_internal = constraints.get(bias_constraint)

    def build(self, input_shape):
        input_dim = tf.TensorShape(input_shape)[-1]
        if input_dim is None: raise ValueError(f"The last dimension of the inputs to `{self.name}` should be defined. Found `None`.")

        # Mu (mean) weights and bias
        self.mu_kernel = self.add_weight(name='mu_kernel', shape=(input_dim, self.units), initializer=self.kernel_initializer_internal, regularizer=self.kernel_regularizer_internal, constraint=self.kernel_constraint_internal, trainable=True)
        if self.use_bias:
            self.mu_bias = self.add_weight(name='mu_bias', shape=(self.units,), initializer=self.bias_initializer_internal, regularizer=self.bias_regularizer_internal, constraint=self.bias_constraint_internal, trainable=True)

        # Sigma (standard deviation) weights and bias
        sigma_init_val_scaled = self.sigma_initializer_value / np.sqrt(float(input_dim))
        self.sigma_kernel = self.add_weight(name='sigma_kernel', shape=(input_dim, self.units), initializer=initializers.Constant(value=sigma_init_val_scaled), trainable=True)
        if self.use_bias:
            self.sigma_bias = self.add_weight(name='sigma_bias', shape=(self.units,), initializer=initializers.Constant(value=sigma_init_val_scaled), trainable=True)

        super().build(input_shape)

    SIGMA_MIN = 0.01

    def call(self, inputs, training=None):
        if training is False:
            outputs = tf.matmul(inputs, self.mu_kernel)
            if self.use_bias:
                outputs = tf.nn.bias_add(outputs, self.mu_bias)
            return self.activation_fn(outputs) if self.activation_fn is not None else outputs

        input_dim_dyn = tf.shape(inputs)[-1]
        epsilon_input = self.f_noise(tf.random.normal(shape=(input_dim_dyn, 1)))
        epsilon_output = self.f_noise(tf.random.normal(shape=(1, self.units)))
        epsilon_kernel = epsilon_input * epsilon_output

        sigma_kernel_floored = tf.maximum(self.sigma_kernel, self.SIGMA_MIN)
        kernel_with_noise = self.mu_kernel + (sigma_kernel_floored * epsilon_kernel)
        outputs = tf.matmul(inputs, kernel_with_noise)

        if self.use_bias:
            epsilon_bias = self.f_noise(tf.random.normal(shape=(self.units,)))
            sigma_bias_floored = tf.maximum(self.sigma_bias, self.SIGMA_MIN)
            bias_with_noise = self.mu_bias + (sigma_bias_floored * epsilon_bias)
            outputs = tf.nn.bias_add(outputs, bias_with_noise)

        return self.activation_fn(outputs) if self.activation_fn is not None else outputs

    def compute_output_shape(self, input_shape):
        return tf.TensorShape(input_shape[:-1]).concatenate(self.units)

    def get_config(self):
        config = super().get_config()
        config.update({
            'units': self.units,
            'activation': tf.keras.activations.serialize(self.activation_fn),
            'sigma_initializer_value': self.sigma_initializer_value,
            'use_bias': self.use_bias,
            'kernel_initializer': initializers.serialize(self.kernel_initializer_internal),
            'bias_initializer': initializers.serialize(self.bias_initializer_internal),
            'kernel_regularizer': regularizers.serialize(self.kernel_regularizer_internal),
            'bias_regularizer': regularizers.serialize(self.bias_regularizer_internal),
            'activity_regularizer': regularizers.serialize(self.activity_regularizer_internal),
            'kernel_constraint': constraints.serialize(self.kernel_constraint_internal),
            'bias_constraint': constraints.serialize(self.bias_constraint_internal),
        })
        return config


def apply_normalization(inputs: Any, config: Optional[NormalizationConfig], name_prefix: str) -> Any:
    if config is None or config.norm_type is None:
        return inputs
    if config.norm_type == 'layer':
        return LayerNormalization(epsilon=config.epsilon, name=f"{name_prefix}_ln")(inputs)
    if config.norm_type == 'batch':
        return BatchNormalization(epsilon=config.epsilon, momentum=config.momentum, name=f"{name_prefix}_bn")(inputs)
    return inputs

def _get_regularizer(l1: Optional[float], l2: Optional[float]) -> Optional[Any]:
    has_l1 = l1 is not None and l1 > 0
    has_l2 = l2 is not None and l2 > 0
    if has_l1 and has_l2: return regularizers.L1L2(l1=l1, l2=l2)
    if has_l1: return regularizers.L1(l1=l1)
    if has_l2: return regularizers.L2(l2=l2)
    return None

def build_mlp_block(inputs: Any, config: MLPBlockConfig, name_prefix: str) -> Any:
    x = inputs
    num_layers = len(config.layers)
    if num_layers == 0:
        # If no layers are defined, but an output activation is set, just apply the activation.
        return Activation(config.output_activation, name=f"{name_prefix}_activation_only")(x) if config.output_activation else x

    for i, layer_cfg in enumerate(config.layers):
        is_last_layer = (i == num_layers - 1)
        # Determine if Noisy Nets should be used on this specific layer
        use_noisy = (config.noisy_layers > 0 and i >= num_layers - config.noisy_layers)
        # Apply output activation only to the final layer in the block, otherwise use the layer's defined activation.
        layer_activation = config.output_activation if is_last_layer and config.output_activation is not None else layer_cfg.activation
        layer_name = f"{name_prefix}_dense_{i+1}"
        kr = _get_regularizer(layer_cfg.kernel_regularizer_l1, layer_cfg.kernel_regularizer_l2)
        br = _get_regularizer(layer_cfg.bias_regularizer_l1, layer_cfg.bias_regularizer_l2)
        ar = _get_regularizer(layer_cfg.activity_regularizer_l1, layer_cfg.activity_regularizer_l2)

        if use_noisy:
            x = NoisyDense(units=layer_cfg.units, activation=layer_activation, use_bias=layer_cfg.use_bias, name=f"{layer_name}_noisy",
                           kernel_regularizer=kr, bias_regularizer=br, activity_regularizer=ar)(x)
        else:
            x = Dense(units=layer_cfg.units, activation=layer_activation, use_bias=layer_cfg.use_bias, name=layer_name,
                      kernel_regularizer=kr, bias_regularizer=br, activity_regularizer=ar)(x)
    return x

def build_attention_block(inputs: Any, config: AttentionBlockConfig, name_prefix: str) -> Any:
    x = inputs
    # If input is a flat vector (rank 2), reshape it to sequence length 1 (rank 3) for MHA.
    if len(inputs.shape) == 2:
        current_dim = inputs.shape[-1]
        if current_dim is None: raise ValueError("Attention block input dimension cannot be None for 2D inputs.")
        x = Reshape((1, current_dim), name=f'{name_prefix}_attn_reshape')(x)

    attn_layer = MultiHeadAttention(
        num_heads=config.num_heads, key_dim=config.key_dim, value_dim=config.value_dim,
        dropout=config.dropout_rate, use_bias=config.use_bias, name=f'{name_prefix}_mha')
    attention_output = attn_layer(query=x, value=x, key=x)

    # Add & Norm (Residual connection)
    x = Add(name=f'{name_prefix}_attn_add')([x, attention_output])
    x = LayerNormalization(epsilon=1e-6, name=f'{name_prefix}_attn_ln')(x)

    # Flatten back to a vector if the input was a vector
    if len(inputs.shape) == 2:
        x = Flatten(name=f'{name_prefix}_attn_flatten')(x)

    # Optional final projection layer
    if config.output_projection_units and config.output_projection_units > 0:
        x = Dense(config.output_projection_units, activation=config.output_projection_activation,
                  name=f'{name_prefix}_attn_projection')(x)
    return x

def build_cnn_block(inputs: Any, config: CNNBlockConfig, name_prefix: str) -> Any:
    x = inputs
    if not config.layers:
        return Flatten(name=f"{name_prefix}_flatten_passthrough")(x) if config.flatten_output and len(x.shape) > 2 else x

    for i, conv_cfg in enumerate(config.layers):
        x = Conv2D(
            filters=conv_cfg.filters, kernel_size=conv_cfg.kernel_size, strides=conv_cfg.strides, padding=conv_cfg.padding,
            activation=conv_cfg.activation, use_bias=conv_cfg.use_bias,
            kernel_regularizer=_get_regularizer(conv_cfg.kernel_regularizer_l1, conv_cfg.kernel_regularizer_l2),
            bias_regularizer=_get_regularizer(conv_cfg.bias_regularizer_l1, conv_cfg.bias_regularizer_l2),
            name=f"{name_prefix}_conv2d_{i+1}")(x)

    return Flatten(name=f"{name_prefix}_cnn_flatten")(x) if config.flatten_output and len(x.shape) > 2 else x

def build_residual_block(inputs: Any, config: ResidualBlockConfig, name_prefix: str) -> Any:
    shortcut = inputs
    strides = config.conv_layer_1_strides

    x = Conv2D(config.conv_layer_1_filters, config.conv_layer_1_kernel_size, strides=strides,
               padding='same', name=f"{name_prefix}_conv1")(inputs)
    x = apply_normalization(x, config.norm_config, f"{name_prefix}_norm1")
    x = Activation(config.activation, name=f"{name_prefix}_act1")(x)

    x = Conv2D(config.conv_layer_2_filters, config.conv_layer_2_kernel_size, strides=1,
               padding='same', name=f"{name_prefix}_conv2")(x)
    x = apply_normalization(x, config.norm_config, f"{name_prefix}_norm2")

    # Projection shortcut (if input/output shapes differ)
    input_channels = tf.keras.backend.int_shape(inputs)[-1]
    if config.use_projection_shortcut_if_needed and (strides != (1, 1) and strides != 1 or input_channels != config.conv_layer_2_filters):
        shortcut = Conv2D(config.conv_layer_2_filters, kernel_size=1, strides=strides,
                          padding='same', name=f"{name_prefix}_shortcut_conv")(inputs)
        shortcut = apply_normalization(shortcut, config.norm_config, f"{name_prefix}_shortcut_norm")

    x = Add(name=f"{name_prefix}_add_shortcut")([shortcut, x])
    x = Activation(config.activation, name=f"{name_prefix}_final_act")(x)
    return x
