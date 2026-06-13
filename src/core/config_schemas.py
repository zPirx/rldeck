# src/core/config_schemas.py
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal, Union

# --- Component Schemas (Order adjusted to be defined before use) ---

class MetadataConfig(BaseModel):
    """Configuration related to run identification and reproducibility."""
    user_description: str = Field("A Grid World experiment.", description="A brief, human-readable description of the run's purpose.")
    game_name: str = Field(..., description="The name of the game being played (e.g., 'snake').")
    tags: List[str] = Field(default_factory=list, description="A list of tags for searching and filtering runs.")
    random_seed: Optional[int] = Field(None, description="A seed for random number generators to ensure reproducibility.")
    run_name_prefix: Optional[str] = Field(None, description="A prefix for the run folder name, used for fine-tuning.")
    continuation_mode: Optional[Literal["finetune", "resume"]] = Field(None, description="Internal flag for trainer on how to handle checkpoints.")

class GameSetupConfig(BaseModel):
    ruleset: str = Field(..., description="ID of the game ruleset to use (e.g., 'snake_v1').")
    grid_size: str = Field(..., pattern=r"^\d+x\d+$", description="Grid dimensions, e.g., '10x10'.")
    ruleset_params: Dict[str, Any] = Field(default_factory=dict, description="Specific parameters for the chosen ruleset.")
    renderer_config: Dict[str, Any] = Field(default_factory=dict, description="Optional renderer-specific settings for CLI runs.")

class MLPBlockConfig(BaseModel):
    units: int = Field(..., gt=0, description="Number of neurons in the dense layer.")
    activation: str = Field("relu", description="Activation function for the layer (e.g., 'relu', 'tanh').")

class FeatureExtractorConfig(BaseModel):
    type: str = Field(..., description="The ID of the feature extractor block (e.g., 'CoreGrid-v1').")
    params: Dict[str, Any] = Field(default_factory=dict, description="Parameters specific to this feature block.")

class AgentConfig(BaseModel):
    type: Literal["single", "multi"] = Field(..., description="Specifies if this is a single-agent or multi-agent setup.")
    algorithm: str = Field(..., description="The learning algorithm to use (e.g., 'ddqn_per', 'rainbow').")
    network: Optional[str] = Field(None, description="The ID of the model architecture to use (e.g., 'feedforward_arch').")
    hyperparameters: Dict[str, Any] = Field(default_factory=dict, description="A dictionary of algorithm-specific hyperparameters.")
    perception: List[FeatureExtractorConfig] = Field(..., min_length=1, description="The list of feature extractor blocks.")

class ReplayBufferConfig(BaseModel):
    type: Literal["uniform", "per"] = Field("per", description="The type of replay buffer: 'uniform' or 'per' (Prioritized).")
    size: int = Field(100000, gt=0, description="The maximum number of experiences to store.")


# --- Main Configuration Schema ---

class RunConfig(BaseModel):
    metadata: MetadataConfig
    game_setup: GameSetupConfig
    agent: AgentConfig
    training: "TrainingConfig"

    networks: Dict[str, Dict[str, Any]] = Field(default_factory=dict)

    output_settings_config: Dict[str, Any] = Field(default_factory=dict)
    checkpoint_manager_config: Dict[str, Any] = Field(default_factory=dict)

    output_base_dir_override: Optional[str] = Field(None, exclude=True)
    internal_resolved_output_dir: Optional[str] = Field(None, exclude=True)
    internal_final_results_only_mode: Optional[bool] = Field(None, exclude=True)

    class Config:
        extra = 'allow'
        protected_namespaces = ()
