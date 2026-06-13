# src/agents/ppo/ppo_config.py
from pydantic import Field, BaseModel
from typing import Optional

class PPOAgentConfig(BaseModel):
    """
    Configuration schema for the Proximal Policy Optimization (PPO) agent.
    """
    algorithm_name: str = Field("ppo", description="Name of the PPO algorithm.")
    network: Optional[str] = Field(None)

    # Core RL Parameters
    learning_rate: float = Field(0.0001, gt=0, description="Learning rate for the optimizer.")
    gamma: float = Field(0.99, ge=0.0, le=1.0, description="Discount factor for future rewards.")

    # PPO Specific Parameters
    clip_epsilon: float = Field(0.1, ge=0.0, le=1.0, description="Clipping range for the importance ratio in the PPO objective.")
    lambda_gae: float = Field(0.95, ge=0.0, le=1.0, description="Lambda for Generalized Advantage Estimation (GAE).")

    # Loss Coefficients
    value_loss_coef: float = Field(0.5, ge=0.0, description="Coefficient for the value function loss.")
    entropy_coef: float = Field(0.01, ge=0.0, description="Coefficient for the entropy bonus, encouraging exploration.")
    kl_coefficient: float = Field(0.2, ge=0.0, description="Coefficient for the KL divergence penalty term, for adaptive PPO.")

    # Optimization
    max_grad_norm: float = Field(0.5, ge=0.0, description="Maximum gradient norm for clipping to prevent exploding gradients.")
    ppo_epochs: int = Field(4, gt=0, description="Number of epochs to update the policy over the collected trajectory.")
    mini_batch_size: int = Field(64, gt=0, description="Size of the mini-batches used during the PPO epochs.")
