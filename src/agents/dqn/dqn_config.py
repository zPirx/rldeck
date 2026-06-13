# src/agents/dqn/dqn_config.py
from pydantic import Field, field_validator, BaseModel
from typing import Optional

class BaseDQNAgentConfig(BaseModel):
    """
    Base configuration schema for DQN-based agents.
    Contains common hyperparameters shared across different DQN variants.
    """
    algorithm_name: str
    network: Optional[str] = Field(None)
    learning_rate: float = Field(0.00025, gt=0)
    gamma: float = Field(0.99, ge=0.0, le=1.0, description="Discount factor for future rewards.")
    n_step: int = Field(1, ge=1, description="Number of steps for N-step returns.")
    target_update_freq_steps: int = Field(300, gt=0, description="Frequency (in training steps) to update the target network.")
    target_network_update_tau: float = Field(1.0, gt=0.0, le=1.0, description="Polyak averaging factor for soft target updates. Tau=1.0 is a hard update.")
    adam_epsilon: float = Field(1.5e-4, description="Epsilon parameter for the Adam optimizer, for numerical stability.")
    clip_rewards_to_one: bool = Field(False, description="Clips all raw rewards to the range [-1.0, 1.0] before storing in the buffer.") # <-- NEW FIELD

class DDQNPerConfig(BaseDQNAgentConfig):
    """
    Configuration for Double DQN with Prioritized Experience Replay.
    """
    algorithm_name: str = "ddqn_per"
    epsilon_start: float = Field(1.0, ge=0.0, le=1.0, description="Initial value for epsilon in epsilon-greedy exploration.")
    epsilon_end: float = Field(0.03, ge=0.0, le=1.0, description="Minimum value for epsilon.")
    epsilon_decay_rate: float = Field(0.998, gt=0.0, le=1.0, description="Multiplicative factor for decaying epsilon each episode.")
    per_alpha: float = Field(0.6, ge=0.0, le=1.0, description="Priority exponent for PER.")
    per_beta_start: float = Field(0.4, ge=0.0, le=1.0, description="Initial value of beta for importance sampling correction in PER.")
    per_beta_steps: int = Field(100000, ge=0, description="Number of training steps over which to anneal beta to 1.0.")

class RainbowConfig(BaseDQNAgentConfig):
    """
    Configuration for the Rainbow agent, which combines multiple DQN improvements.
    This includes distributional RL (C51) specific parameters.
    """
    algorithm_name: str = "rainbow"
    per_alpha: float = Field(0.5, ge=0.0, le=1.0, description="Priority exponent for PER.")
    per_beta_start: float = Field(0.4, ge=0.0, le=1.0, description="Initial value of beta for importance sampling correction in PER.")
    per_beta_steps: int = Field(200000, ge=0, description="Number of training steps over which to anneal beta to 1.0.")

    # C51 / Distributional RL parameters
    num_atoms: int = Field(51, gt=1, description="Number of atoms for C51/Rainbow distributional agents.")
    v_min: float = Field(-10.0, description="Minimum value of the support for the value distribution.")
    v_max: float = Field(10.0, description="Maximum value of the support for the value distribution.")

    @field_validator('v_max')
    @classmethod
    def v_max_must_be_greater_than_v_min(cls, v: float, info):
        if 'v_min' in info.data and v <= info.data['v_min']:
            raise ValueError("v_max must be strictly greater than v_min for distributional RL.")
        return v
