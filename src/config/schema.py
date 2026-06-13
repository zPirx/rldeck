# src/config/schema.py

import os
from typing import List, Dict, Any, Optional, Literal, Union
from pydantic import BaseModel, Field

class MetadataConfig(BaseModel):
    """Meta-information about the run."""
    game_name: str = Field(..., description="The game engine to use (e.g. 'snake').")
    run_name_prefix: Optional[str] = Field(None, description="Prefix for output folder.")
    user_description: str = Field("No description", description="Human readable note.")
    tags: List[str] = Field(default_factory=list, description="Search tags.")
    random_seed: Optional[int] = Field(42, description="Global seed for reproducibility.")
    continuation_mode: Optional[Literal["finetune", "resume"]] = None

class RuleSetConfig(BaseModel):
    """Parameters specific to the game logic."""
    ruleset_id: str = Field(..., description="Registry ID of the ruleset.")
    model_config = {"extra": "allow"}

class GameSetupConfig(BaseModel):
    """Environment configuration."""
    grid_size: str = Field("10x10", pattern=r"^\d+x\d+$")
    # Aliases map old config keys (YAML) to new field names
    ruleset_settings: RuleSetConfig = Field(..., alias="ruleset_params")
    renderer_settings: Dict[str, Any] = Field(default_factory=dict, alias="renderer_config")

    model_config = {"populate_by_name": True}

class FeatureExtractorConfig(BaseModel):
    type: str = Field(..., description="Registry ID of the extractor.")
    params: Dict[str, Any] = Field(default_factory=dict)

class ModelArchitectureConfig(BaseModel):
    """Defines a neural network architecture."""
    builder: str = Field(..., description="Registry ID of the model builder.")
    model_config = {"extra": "allow"}

class AgentConfig(BaseModel):
    """Defines the agent(s) and their algorithms."""
    type: Literal["single", "multi"] = "single"
    algorithm: str = Field(..., description="Algorithm ID (e.g. 'dqn', 'ppo').")
    network: Optional[str] = Field(None, description="ID reference to networks.")
    hyperparameters: Dict[str, Any] = Field(default_factory=dict)
    perception: List[FeatureExtractorConfig] = Field(default_factory=list)

class ReplayBufferConfig(BaseModel):
    type: Literal["uniform", "per", "prioritized"] = "uniform"
    size: int = 100000

class CheckpointConfig(BaseModel):
    checkpoint_mode: Literal["Keep All (Numbered Folders)", "Overwrite Single Latest Checkpoint"] = "Keep All (Numbered Folders)"
    save_final_checkpoint: bool = True
    save_interim_checkpoints: bool = False
    checkpoint_interval_episodes: int = 500

class OutputConfig(BaseModel):
    save_final_outputs: bool = True
    save_interim_outputs: bool = False
    video_saving_params: Dict[str, Any] = Field(default_factory=dict)
    base_dir: str = "output"

class CurriculumStageConfig(BaseModel):
    start_length: int
    promotion_threshold: float
    description: str = ""

class VecEnvConfig(BaseModel):
    enabled: bool = False
    num_envs: int = 8
    steps_per_collect: int = 256

class CurriculumConfig(BaseModel):
    enabled: bool = False
    rolling_window: int = 100
    promotion_window: int = 50
    demotion_enabled: bool = False
    demotion_threshold_fraction: float = 0.7
    log_stage_changes: bool = True
    stages: List[CurriculumStageConfig] = Field(default_factory=lambda:[
        CurriculumStageConfig(start_length=3, promotion_threshold=5.0, description="Beginner: find food"),
        CurriculumStageConfig(start_length=8, promotion_threshold=12.0, description="Novice: basic avoidance"),
        CurriculumStageConfig(start_length=15, promotion_threshold=20.0, description="Intermediate: body management"),
        CurriculumStageConfig(start_length=22, promotion_threshold=30.0, description="Advanced: tight spaces"),
        CurriculumStageConfig(start_length=30, promotion_threshold=999.0, description="Expert: endgame survival"),
    ])

class TrainerConfig(BaseModel):
    """Configuration for the training loop."""
    num_episodes: int = 1000
    max_steps_per_episode: Optional[int] = None
    train_frequency_steps: int = 1
    batch_size: int = 64
    min_buffer_for_training: int = 1000
    smoothing_window: int = 100
    summary_log_interval_episodes: int = 100

    replay_buffer: ReplayBufferConfig
    curriculum: CurriculumConfig = Field(default_factory=CurriculumConfig)
    parallelism: VecEnvConfig = Field(default_factory=VecEnvConfig)

    # Mapped aliases for backward compatibility with TUI
    checkpointing: CheckpointConfig = Field(default_factory=CheckpointConfig, alias="checkpoint_manager_config")
    output: OutputConfig = Field(default_factory=OutputConfig, alias="output_settings_config")

    ipc_port: Optional[int] = None

    device: Literal["auto", "cpu", "gpu"] = "auto"
    mixed_precision: bool = False

    model_config = {"populate_by_name": True}

class RunConfig(BaseModel):
    """The Master Configuration Object."""
    _base_: Optional[str] = None

    metadata: MetadataConfig
    game_setup: GameSetupConfig
    agent: AgentConfig
    training: TrainerConfig

    networks: Dict[str, ModelArchitectureConfig] = Field(default_factory=dict)

    # Internal fields handled by the system
    internal_resolved_output_dir: Optional[str] = None

    model_config = {"populate_by_name": True, "extra": "allow"}
