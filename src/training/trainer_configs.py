# src/training/trainer_configs.py

from pydantic import BaseModel, Field
from typing import Optional, Literal, Dict, List

class CurriculumStageConfig(BaseModel):
    """Defines a single difficulty level for curriculum learning."""
    start_length: int
    promotion_threshold: float
    description: str = ""

class VecEnvConfig(BaseModel):
    enabled: bool = False
    num_envs: int = 8
    steps_per_collect: int = 256

class CurriculumConfig(BaseModel):
    """Configuration for the curriculum learning system."""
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

class ReplayBufferConfig(BaseModel):
    """Configuration for the replay buffer."""
    type: Literal["uniform", "per", "prioritized"] = Field("prioritized", description="The type of replay buffer to use.")
    size: int = Field(100000, gt=0, description="The maximum number of experiences to store in the buffer.")

class TrainerConfig(BaseModel):
    """Configuration for the main UnifiedTrainer."""
    num_episodes: int = Field(1000, gt=0)
    max_steps_per_episode: Optional[int] = Field(None, gt=0)
    replay_buffer: ReplayBufferConfig
    batch_size: int = Field(64, gt=0)
    train_frequency_steps: int = Field(1, gt=0, description="How often to perform a learning update, in environment steps.")
    min_buffer_for_training: int = Field(1000, ge=0, description="Number of experiences to collect before training begins.")
    smoothing_window: int = Field(100, gt=0, description="Number of episodes for calculating moving average metrics.")
    summary_log_interval_episodes: int = Field(100, gt=0, description="Interval for sampling episode data in summaries and logs.")
    ipc_port: Optional[int] = Field(None, ge=0, le=65535, description="TCP Port for IPC commands from the UI.")
    device: Literal["auto", "cpu", "gpu"] = "auto"
    mixed_precision: bool = False
    curriculum: CurriculumConfig = Field(default_factory=CurriculumConfig)
    parallelism: VecEnvConfig = Field(default_factory=VecEnvConfig)

class CheckpointManagerConfig(BaseModel):
    """Configuration for the CheckpointManager."""
    checkpoint_mode: Literal["Keep All (Numbered Folders)", "Overwrite Single Latest Checkpoint"] = "Keep All (Numbered Folders)"
    save_final_checkpoint: bool = Field(True, description="Whether to save a final checkpoint upon successful run completion.")
    save_interim_checkpoints: bool = Field(False, description="Whether to save checkpoints at regular intervals during training.")
    checkpoint_interval_episodes: int = Field(500, gt=0, description="The interval (in episodes) for saving interim checkpoints.")

class AdaptiveRewardRuleConfig(BaseModel):
    """Configuration for a single rule within the adaptive reward system."""
    enable: bool = False
    thresholds: Dict[str, float] = Field(default_factory=dict)
    step_adjust: float = 0.0
    closer_adjust: float = 0.0
    further_adjust: float = 0.0

class AdaptiveRewardManagerConfig(BaseModel):
    """Configuration for the AdaptiveRewardManager."""
    enable_adaptive_rewards: bool = False
    adapt_check_freq_episodes: int = Field(100, gt=0)
    adapt_analysis_window_episodes: int = Field(50, gt=10)
    rules: Dict[str, AdaptiveRewardRuleConfig] = Field(default_factory=dict)

# Explicitly list all models for export to resolve import issues
__all__ =[
    "CurriculumStageConfig",
    "VecEnvConfig",
    "CurriculumConfig",
    "ReplayBufferConfig",
    "TrainerConfig",
    "CheckpointManagerConfig",
    "AdaptiveRewardRuleConfig",
    "AdaptiveRewardManagerConfig"
]
