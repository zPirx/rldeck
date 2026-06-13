# src/engine/rulesets/snake/snake_ruleset_config.py

from pydantic import Field
from typing import Optional

from src.core.config_schemas import BaseRuleSetConfig

class SnakeRuleSetConfig(BaseRuleSetConfig):
    """Configuration for the Snake game mode (ruleset)."""
    ruleset_id: str = "snake_v1"

    # Core Gameplay
    reward_food: float = Field(10.0, description="Reward received for eating food.")
    reward_death: float = Field(-10.0, description="Penalty for dying (collision or timeout).")
    max_steps_food_factor: float = Field(2.0, gt=0, description="Multiplier for grid area to determine max steps without food before timeout.")
    clip_rewards_for_rainbow: bool = Field(False, description="Whether to clip rewards to [-1, 0, 1], required for Rainbow DQN.")

    # Single-Agent Reward Shaping
    reward_step: float = Field(-0.001, description="Small penalty/reward for each step taken.")
    reward_closer: float = Field(0.03, description="Reward for moving closer to food (heuristic shaping).")
    reward_further: float = Field(-0.05, description="Penalty for moving further from food (heuristic shaping).")
    potential_based_shaping: bool = Field(False, description="Whether to use Potential-Based Reward Shaping instead of heuristic shaping.")
    pbrs_scale_factor: float = Field(0.1, ge=0)
    gamma_for_pbrs: float = Field(0.99, ge=0, le=1)

    # Multi-Agent Specific Rules
    reward_win: float = Field(1.0, description="[Multi-Agent] Reward for the winning agent.")
    reward_lose: float = Field(-1.0, description="[Multi-Agent] Penalty for the losing agent.")
    reward_draw: float = Field(-0.5, description="[Multi-Agent] Penalty for all agents in case of a draw.")
    reward_shared_food: float = Field(0.0, description="[Multi-Agent] Reward given to all agents when any agent eats food.")
    reward_early_head_on_penalty: float = Field(-2.0, description="[Multi-Agent] Stronger penalty for early head-on collisions.")
    early_collision_threshold_steps: int = Field(10, gt=0)
    asymmetric_start: bool = Field(True, description="[Multi-Agent] Whether to slightly offset agent starting positions.")
