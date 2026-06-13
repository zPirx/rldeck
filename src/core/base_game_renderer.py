# src/core/base_game_renderer.py

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
import numpy as np

# Forward declaration or type hint for BaseEnvironment to avoid circular dependency
# if BaseEnvironment were to import BaseGameRenderer directly.
# However, BaseGameRenderer only takes it as a constructor arg, so a direct import might be fine
# if BaseEnvironment itself doesn't import BaseGameRenderer.
# For now, let's assume direct import of BaseEnvironment is safe.
from .base_env import BaseEnvironment


class BaseGameRenderer(ABC):
    def __init__(self,
                 env_instance_ref: BaseEnvironment,
                 renderer_config: Dict[str, Any]):
        self.env = env_instance_ref # Reference to the environment instance
        self.config = renderer_config # Renderer-specific configuration

    @abstractmethod
    def initialize_display(self, width: int, height: int, caption: str):
        pass

    @abstractmethod
    def render_frame(self, mode: str = 'human', game_state_override: Optional[Dict[str, Any]] = None) -> Optional[np.ndarray]:
        pass

    @abstractmethod
    def close_display(self):
        pass

    def handle_input(self) -> Optional[Any]:
        return None

    def get_last_human_action(self, clear_after_read: bool = True) -> Optional[Any]:
        return None
