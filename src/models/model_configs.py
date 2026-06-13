# src/models/model_configs.py
from pydantic import BaseModel, Field
from typing import List, Tuple, Optional, Literal, Union, Dict, Any

# --- Base and Primitive Block Configurations ---

class BaseComponentConfig(BaseModel):
    # This allows the model factory to receive a dictionary with keys for
    # multiple architecture types, and each Pydantic model will only parse
    # the fields it recognizes, ignoring the rest.
    model_config = {"extra": "ignore"}

class BaseArchitectureConfig(BaseComponentConfig):
    builder: str = Field(...)

class DenseLayerConfig(BaseComponentConfig):
    units: int = Field(..., gt=0)
    activation: Optional[str] = 'relu'
    use_bias: bool = True
    kernel_regularizer_l1: Optional[float] = Field(None, ge=0)
    kernel_regularizer_l2: Optional[float] = Field(None, ge=0)
    bias_regularizer_l1: Optional[float] = Field(None, ge=0)
    bias_regularizer_l2: Optional[float] = Field(None, ge=0)
    activity_regularizer_l1: Optional[float] = Field(None, ge=0)
    activity_regularizer_l2: Optional[float] = Field(None, ge=0)

class MLPBlockConfig(BaseComponentConfig):
    layers: List[DenseLayerConfig] = Field(default_factory=list)
    noisy_layers: int = Field(0, ge=0)
    output_activation: Optional[str] = None

class AttentionBlockConfig(BaseComponentConfig):
    num_heads: int = Field(4, gt=0)
    key_dim: int = Field(32, gt=0)
    value_dim: Optional[int] = None
    dropout_rate: float = Field(0.0, ge=0.0, lt=1.0)
    use_bias: bool = True
    output_projection_units: Optional[int] = Field(None, gt=0)
    output_projection_activation: Optional[str] = None

class ConvLayerConfig(BaseComponentConfig):
    filters: int = Field(..., gt=0)
    kernel_size: Union[int, Tuple[int, int]] = Field(...)
    strides: Union[int, Tuple[int, int]] = Field((1, 1))
    padding: Literal['valid', 'same'] = 'valid'
    activation: Optional[str] = 'relu'
    use_bias: bool = True
    kernel_regularizer_l1: Optional[float] = Field(None, ge=0)
    kernel_regularizer_l2: Optional[float] = Field(None, ge=0)
    bias_regularizer_l1: Optional[float] = Field(None, ge=0)
    bias_regularizer_l2: Optional[float] = Field(None, ge=0)

class CNNBlockConfig(BaseComponentConfig):
    layers: List[ConvLayerConfig] = Field(default_factory=list)
    flatten_output: bool = Field(True)

class NormalizationConfig(BaseComponentConfig):
    norm_type: Optional[Literal['layer', 'batch']] = None
    epsilon: float = Field(1e-3, gt=0)
    momentum: float = Field(0.99, gt=0, lt=1)

class ResidualBlockConfig(BaseComponentConfig):
    conv_layer_1_filters: int = Field(..., gt=0)
    conv_layer_1_kernel_size: Union[int, Tuple[int, int]] = Field(3)
    conv_layer_1_strides: Union[int, Tuple[int, int]] = Field(1)
    conv_layer_2_filters: int = Field(..., gt=0)
    conv_layer_2_kernel_size: Union[int, Tuple[int, int]] = Field(3)
    activation: str = 'relu'
    norm_config: Optional[NormalizationConfig] = None
    use_projection_shortcut_if_needed: bool = True

# --- Network Head Configurations ---

class ValueHeadConfig(BaseComponentConfig):
    mlp_config: MLPBlockConfig = Field(default_factory=lambda: MLPBlockConfig(layers=[DenseLayerConfig(units=1)], output_activation=None))
    output_units: Literal[1] = 1
    output_activation: Optional[Literal[None]] = None

class AdvantageHeadConfig(BaseComponentConfig):
    mlp_config: MLPBlockConfig
    output_activation: Optional[Literal[None]] = None

class DuelingNetworkHeadConfig(BaseComponentConfig):
    value_stream: MLPBlockConfig = Field(default_factory=MLPBlockConfig)
    advantage_stream: MLPBlockConfig = Field(default_factory=MLPBlockConfig)

class C51HeadConfig(MLPBlockConfig):
    """Configuration for the C51 distributional head, which is a type of MLP block."""
    pass


# --- Full Architecture Configurations ---

class StandardMLPNetworkConfig(BaseArchitectureConfig):
    builder: str = "feedforward"
    feature_input_type: Literal['flattened_vector', 'image'] = 'flattened_vector'
    conv_layers: Optional[CNNBlockConfig] = None
    dense_layers: Optional[MLPBlockConfig] = None
    q_head_config: Optional[MLPBlockConfig] = None
    dueling_head: Optional[DuelingNetworkHeadConfig] = None
    c51_head: Optional[C51HeadConfig] = None

class AttentionMLPNetworkConfig(StandardMLPNetworkConfig):
    builder: str = "attention"
    use_attention: bool = Field(True, description="Whether to apply the feature group attention mechanism.")
    feature_groups: List[Dict[str, Any]] = Field([], description="Metadata about feature groups, injected by the model factory.")
    pre_attention_config: Optional[MLPBlockConfig] = None
    attention_block_config: Optional[AttentionBlockConfig] = None # This is for standard MHA, not our custom layer
    post_attention_config: Optional[MLPBlockConfig] = Field(default_factory=lambda: MLPBlockConfig(layers=[]))

class ActorNetworkConfig(BaseArchitectureConfig):
    builder: str = "marl_actor"
    feature_input_type: Literal['flattened_vector'] = 'flattened_vector'
    mlp_config: MLPBlockConfig
    output_activation: str = 'linear'

class CriticNetworkConfig(BaseArchitectureConfig):
    builder: str = "marl_critic"
    state_processing_mlp_config: Optional[MLPBlockConfig] = None
    action_processing_mlp_config: Optional[MLPBlockConfig] = None
    merged_mlp_config: MLPBlockConfig
    output_units: Literal[1] = 1
    output_activation: Optional[Literal[None]] = None

class QMIXMixerNetworkConfig(BaseArchitectureConfig):
    builder: str = "qmix"
    mixer_embedding_dim: int = Field(32, gt=0)
    hypernet_w1_config: MLPBlockConfig = Field(default_factory=MLPBlockConfig)
    hypernet_b1_config: MLPBlockConfig = Field(default_factory=MLPBlockConfig)
    hypernet_w2_config: MLPBlockConfig = Field(default_factory=MLPBlockConfig)
    hypernet_b2_config: MLPBlockConfig = Field(default_factory=MLPBlockConfig)
    hypernet_final_b_config: Optional[MLPBlockConfig] = None
