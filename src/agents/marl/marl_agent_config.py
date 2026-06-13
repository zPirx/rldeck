# src/agents/marl/marl_agent_config.py

from pydantic import Field, BaseModel
from typing import Optional

class MARLAgentConfig(BaseModel):
    """
    Configuration schema for a Multi-Agent DDPG (MADDPG) agent team.
    These hyperparameters are shared across all agents in the team.
    """
    actor_network: str = Field("marl_actor")
    critic_network: str = Field("marl_critic")

    actor_learning_rate: float = Field(0.0001, gt=0)
    critic_learning_rate: float = Field(0.001, gt=0)

    gamma: float = Field(0.99, ge=0.0, le=1.0, description="Discount factor for future rewards.")
    tau: float = Field(0.005, gt=0, lt=1.0, description="Soft update factor for target networks.")

    gumbel_temp_start: float = Field(1.0, ge=0.01, description="Initial temperature for Gumbel-Softmax exploration.")
    gumbel_temp_end: float = Field(0.1, ge=0.01, description="Final temperature for Gumbel-Softmax.")
    gumbel_temp_decay_steps: int = Field(50000, ge=0, description="Number of training updates over which to anneal temperature.")

    actor_gradient_clip_norm: Optional[float] = Field(1.0, gt=0, description="Maximum norm for clipping actor gradients.")
    critic_gradient_clip_norm: Optional[float] = Field(1.0, gt=0, description="Maximum norm for clipping critic gradients.")
