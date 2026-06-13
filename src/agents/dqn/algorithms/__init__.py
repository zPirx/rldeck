# src/agents/dqn/algorithms/__init__.py

from src.core.component_registry import ALGORITHM_REGISTRY
from .ddqn_per import DDQNPerAlgorithm
from .rainbow import RainbowAlgorithm

# Manual registration of the algorithm modules
ALGORITHM_REGISTRY.register("ddqn_per", DDQNPerAlgorithm)
ALGORITHM_REGISTRY.register("rainbow", RainbowAlgorithm)

__all__ = ["DDQNPerAlgorithm", "RainbowAlgorithm"]
