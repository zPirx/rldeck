# src/core/n_step_transformer.py
import numpy as np
from typing import Any, Dict, Optional, Union, List, Tuple
from src.core.base_agent_types import Experience

class NStepExperienceTransformer:
    """
    Handles the accumulation and transformation of single-step experiences
    into N-step return experiences using a dynamic ring buffer.

    Supports both flat NumPy arrays and Hybrid Dictionaries.
    """
    def __init__(self, n_step: int, gamma: float, state_shape: Any):
        if n_step < 1:
            raise ValueError(f"n_step must be >= 1, got {n_step}")

        self.n_step = n_step
        self.gamma = gamma
        self.n_step_discounts = np.array([self.gamma**i for i in range(self.n_step)], dtype=np.float32)

        # Buffer stores tuples of (state, action, reward)
        self.buffer: List[Tuple[Any, int, float]] =[]

    def process_step(self,
                     state: Any,
                     action: int,
                     reward: float,
                     next_state: Any,
                     done: bool) -> Optional[Union[Experience, List[Experience]]]:

        self.buffer.append((state, action, float(reward)))

        # If we haven't reached N steps and the episode is still going, wait.
        if len(self.buffer) < self.n_step and not done:
            return None

        # Standard N-Step processing
        if not done:
            s_t, a_t, _ = self.buffer[0]
            rewards = [step[2] for step in self.buffer]
            n_step_reward = np.dot(rewards, self.n_step_discounts)

            exp = Experience(
                state=s_t,
                action=a_t,
                reward=float(n_step_reward),
                next_state=next_state,
                done=0.0
            )
            self.buffer.pop(0)
            return exp

        # CRITICAL FIX: The episode ended (Death or Timeout).
        # We must flush the ENTIRE remaining buffer.
        # This properly assigns the heavy death penalty backwards through time.
        else:
            experiences =[]
            while self.buffer:
                s_t, a_t, _ = self.buffer[0]
                rewards = [step[2] for step in self.buffer]
                # Discount sequence matches the remaining items
                n_step_reward = np.dot(rewards, self.n_step_discounts[:len(rewards)])

                exp = Experience(
                    state=s_t,
                    action=a_t,
                    reward=float(n_step_reward),
                    next_state=next_state,
                    done=1.0
                )
                experiences.append(exp)
                self.buffer.pop(0)

            return experiences

    def reset(self):
        self.buffer.clear()
