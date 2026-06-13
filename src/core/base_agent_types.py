# src/core/base_agent_types.py
from abc import abstractmethod
from typing import Any, Dict, List, Optional, Tuple, Union
from pydantic import BaseModel, Field

import numpy as np
from src.core.base_agent import BaseAgent

class Experience(BaseModel):
    """A universal data container for a single time-step experience."""
    state: Any = Field(..., description="The state feature vector (s_t).")
    action: Any = Field(..., description="The action taken (a_t).")
    reward: float = Field(..., description="The reward received (r_t).")
    next_state: Any = Field(..., description="The next state feature vector (s_{t+1}).")
    done: float = Field(..., description="The done flag (d_t).")
    priority_error: Optional[float] = Field(None, description="The TD error for PER sampling.")
    n_step_value: Optional[int] = Field(None, description="The N in N-step return, if applicable.")

    class Config:
        arbitrary_types_allowed = True

class BaseOffPolicyAgent(BaseAgent):
    """Abstract Base Class for agents that learn from a replay buffer."""

    @abstractmethod
    def learn(self, batch: Dict[str, Any]) -> Dict[str, Any]:
        """Performs a learning update from a batch of experiences."""
        pass

    def remember_experience(self, state: Any, action: Any, reward: float,
                            next_state: Any, done: bool,
                            raw_obs: Optional[Dict[str, Any]] = None,
                            next_raw_obs: Optional[Dict[str, Any]] = None
                           ) -> Optional[Union[Experience, List[Experience]]]:
        """Processes a raw step into one or more standardized Experience objects."""

        # Handle Dictionary states (Hybrid inputs) vs Array states
        s = state
        ns = next_state

        # If numpy array, ensure float32
        if isinstance(state, np.ndarray):
            s = state.astype(np.float32)
        if isinstance(next_state, np.ndarray):
            ns = next_state.astype(np.float32)

        experience = Experience(
            state=s,
            action=action,
            reward=reward,
            next_state=ns,
            done=float(done)
        )
        return experience

class BaseOnPolicyAgent(BaseAgent):
    """Abstract Base Class for agents that learn from a full trajectory."""

    @abstractmethod
    def learn_from_trajectory(self, trajectory: List[Tuple]) -> Dict[str, Any]:
        """Performs a learning update from a complete episode's trajectory."""
        pass

    # Shim for the new 'update' protocol
    def update(self, batch: Dict[str, Any]) -> Dict[str, float]:
        if "trajectory" in batch:
            return self.learn_from_trajectory(batch["trajectory"])
        return {}

    def remember_experience(self, state: Any, action: Any, reward: float,
                            next_state: Any, done: bool,
                            raw_obs: Optional[Dict[str, Any]] = None,
                            next_raw_obs: Optional[Dict[str, Any]] = None
                           ) -> Optional[Tuple]:
        """On-policy agents collect a simple tuple for later batch processing."""
        return (state, action, reward, float(done))
