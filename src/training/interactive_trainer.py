# src/training/interactive_trainer.py

from typing import Any, Dict, Optional, Union, List, Tuple
import numpy as np
from src.core.base_agent import BaseAgent
from src.core.replay_buffer import ReplayBuffer, PrioritizedReplayBuffer
from src.core.base_agent_types import Experience

class InteractiveTrainerError(Exception):
    pass

class InteractiveTrainer:
    def __init__(self,
                 agent_to_train: BaseAgent,
                 replay_buffer: Union[ReplayBuffer, PrioritizedReplayBuffer],
                 config: Dict[str, Any]): # Config specific to interactive training mode

        if not isinstance(agent_to_train, BaseAgent):
            raise InteractiveTrainerError("agent_to_train must be an instance of BaseAgent.")
        if not isinstance(replay_buffer, (ReplayBuffer, PrioritizedReplayBuffer)):
            # Add MARLReplayBuffer here if interactive training is extended to MARL agents
            raise InteractiveTrainerError("Unsupported replay_buffer type for InteractiveTrainer.")

        self.agent = agent_to_train
        self.replay_buffer = replay_buffer # This buffer is managed externally (e.g., by InteractivePlayThread)
        self.config = config

        self.batch_size: int = self.config.get("batch_size", 32)
        if self.batch_size <= 0: raise InteractiveTrainerError("batch_size must be positive.")

        self.learn_every_n_experiences: int = self.config.get("learn_every_n_experiences", 1)
        if self.learn_every_n_experiences <= 0: self.learn_every_n_experiences = 1

        self.train_call_counter: int = 0
        self.experiences_since_last_learn: int = 0
        self.last_reported_loss: Optional[float] = None

    def add_experience_and_learn(self, experience_tuple: Tuple[np.ndarray, Any, float, np.ndarray, bool]):
        # Convert the raw tuple into a standardized Experience object.
        state, action, reward, next_state, done = experience_tuple
        experience = Experience(
            state=state,
            action=action,
            reward=reward,
            next_state=next_state,
            done=float(done)
        )
        self.replay_buffer.add(experience) # Pass the single object
        self.experiences_since_last_learn += 1

        if self.experiences_since_last_learn >= self.learn_every_n_experiences and \
           len(self.replay_buffer) >= self.batch_size:

            sampled_data = self.replay_buffer.sample(self.batch_size)
            if sampled_data is None: return

            try:
                loss_info_dict = self.agent.learn(sampled_data)
                self.last_reported_loss = loss_info_dict.get("loss") # Standard key for DQNAgent

                if isinstance(self.replay_buffer, PrioritizedReplayBuffer) and \
                   "indices" in sampled_data and "td_errors" in loss_info_dict:
                    tree_indices = sampled_data["indices"]
                    td_errors_np = loss_info_dict["td_errors"]
                    if isinstance(td_errors_np, np.ndarray) and tree_indices is not None:
                        self.replay_buffer.update_priorities(tree_indices, np.abs(td_errors_np))

                self.train_call_counter += 1
                self.experiences_since_last_learn = 0

            except Exception as e_learn:
                print(f"Error [InteractiveTrainer] during agent.learn(): {e_learn}", flush=True)

    def get_agent_for_play(self) -> BaseAgent:
        return self.agent

    def get_last_loss(self) -> Optional[float]:
        return self.last_reported_loss

    def get_train_stats(self) -> Dict[str, Any]:
        return {
            "total_learn_calls": self.train_call_counter,
            "buffer_size_current": len(self.replay_buffer),
            "buffer_capacity": self.replay_buffer.capacity,
            "last_loss": self.last_reported_loss
        }



54.2s
Use Arrow Up and Arrow Down to select a turn, Enter to jump to it, and Escape to return to the chat.
