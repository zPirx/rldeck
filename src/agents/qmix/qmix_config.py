# src/agents/qmix/qmix_config.py
from pydantic import Field, BaseModel
from typing import Optional

class QMIXConfig(BaseModel):
    """
    Configuration schema for a QMIX agent team.
    """
    algorithm_name: str = Field("qmix", description="Name of the QMIX algorithm.")
    agent_network: str = Field("qmix_agent_network")
    mixer_network: str = Field("qmix_arch")

    learning_rate: float = Field(0.0005, gt=0)
    gamma: float = Field(0.99, ge=0.0, le=1.0, description="Discount factor for future rewards.")
    tau: float = Field(0.005, gt=0, lt=1.0, description="Soft update factor for target networks.")

    # Epsilon-Greedy Exploration Parameters
    epsilon_start: float = Field(1.0, ge=0.0, le=1.0)
    epsilon_end: float = Field(0.05, ge=0.0, le=1.0)
    epsilon_decay_steps: int = Field(50000, ge=0, description="Number of timesteps over which to anneal epsilon.")

    # Mixing Network Specific
    mixer_embedding_dim: int = Field(32, gt=0, description="Dimension of the mixing network's embedding layer.")

    gradient_clip_norm: float = Field(10.0, gt=0, description="Maximum norm for clipping gradients.")
