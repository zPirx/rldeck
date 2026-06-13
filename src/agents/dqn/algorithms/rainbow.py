# src/agents/dqn/algorithms/rainbow.py
from typing import Type, Dict, Any
from pydantic import BaseModel
import tensorflow as tf

from src.core.base_algorithm import BaseAlgorithm, Strategy
from src.core.base_agent import BaseAgent
from src.agents.dqn.dqn_agent import DQNAgent
from src.agents.dqn.dqn_config import RainbowConfig
from src.agents.dqn.strategies.action_strategy import NoisyNetsStrategy
from src.agents.dqn.strategies.train_step_strategy import DistributionalQTrainStepStrategy

class RainbowAlgorithm(BaseAlgorithm):
    """Encapsulates the specific combination of strategies for the Rainbow algorithm."""
    @staticmethod
    def get_name() -> str:
        return "rainbow"

    @staticmethod
    def get_config_schema() -> Type[BaseModel]:
        return RainbowConfig

    @staticmethod
    def get_agent_class() -> Type[BaseAgent]:
        """Returns the agent class this algorithm is designed for."""
        return DQNAgent

    def create_strategies(self, config: RainbowConfig, **kwargs) -> Dict[str, Strategy]:
        # Calculate z_atoms here, where both strategies can access the result.
        v_min = tf.constant(config.v_min, dtype=tf.float32)
        v_max = tf.constant(config.v_max, dtype=tf.float32)
        z_atoms = tf.linspace(v_min, v_max, config.num_atoms)

        # Pass z_atoms to both the action and train strategies
        action_strategy = NoisyNetsStrategy(z_atoms=z_atoms)
        train_strategy = DistributionalQTrainStepStrategy(agent_config=config)
        train_strategy.z_atoms = z_atoms

        return {
            "action_strategy": action_strategy,
            "train_strategy": train_strategy
        }

    def get_model_output_spec(self, config: RainbowConfig) -> Dict[str, Any]:
        return {
            "head_type_hint": "c51_distributional",
            "num_atoms": config.num_atoms
        }
