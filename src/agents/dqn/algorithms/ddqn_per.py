# src/agents/dqn/algorithms/ddqn_per.py
from typing import Dict, Type, Any
from pydantic import BaseModel

from src.core.base_algorithm import BaseAlgorithm, Strategy
from src.core.base_agent import BaseAgent
from src.agents.dqn.dqn_agent import DQNAgent
from src.agents.dqn.dqn_config import DDQNPerConfig
from src.agents.dqn.strategies.action_strategy import EpsilonGreedyStrategy, NoisyNetsStrategy
from src.agents.dqn.strategies.target_q_strategy import DoubleDQNTargetQ
from src.agents.dqn.strategies.train_step_strategy import StandardQTrainStepStrategy

class DDQNPerAlgorithm(BaseAlgorithm):
    """Encapsulates the DDQN with Prioritized Experience Replay algorithm."""
    @staticmethod
    def get_name() -> str:
        return "ddqn_per"

    @staticmethod
    def get_config_schema() -> Type[BaseModel]:
        return DDQNPerConfig

    @staticmethod
    def get_agent_class() -> Type[BaseAgent]:
        """Returns the agent class this algorithm is designed for."""
        return DQNAgent

    def create_strategies(self, config: DDQNPerConfig, **kwargs) -> Dict[str, Strategy]:
        is_model_noisy = kwargs.get('is_model_noisy', False)

        if is_model_noisy:
            action_strategy = NoisyNetsStrategy()
        else:
            action_strategy = EpsilonGreedyStrategy(
                epsilon_start=config.epsilon_start,
                epsilon_end=config.epsilon_end,
                epsilon_decay_rate=config.epsilon_decay_rate
            )

        target_q_strategy = DoubleDQNTargetQ()
        train_strategy = StandardQTrainStepStrategy(
            agent_config=config,
            target_q_strategy=target_q_strategy
        )

        return {
            "action_strategy": action_strategy,
            "train_strategy": train_strategy
        }

    def get_model_output_spec(self, config: DDQNPerConfig) -> Dict[str, Any]:
        return {"head_type_hint": "standard_q_values"}
