# src/training/checkpoint_manager.py
import os
import json
import shutil
import datetime
import numpy as np
import pickle
import logging
from typing import Any, Dict, List, Optional

from src.core.base_agent import BaseAgent
from .trainer_configs import CheckpointManagerConfig
from src.core.errors import CheckpointError
from src.utils.general_utils import robust_json_encoder
from src.training.marl_replay_buffer import MARLReplayBuffer

logger = logging.getLogger(__name__)

class CheckpointManager:
    def __init__(self, checkpoint_base_dir: str, run_config_to_save_with_checkpoint: Dict[str, Any], manager_config: CheckpointManagerConfig):
        self.base_dir = checkpoint_base_dir
        os.makedirs(self.base_dir, exist_ok=True)
        self.run_config_full_dict = run_config_to_save_with_checkpoint
        self.config = manager_config

    def _get_checkpoint_path_for_episode(self, episode_num: int, is_final: bool = False) -> str:
        base_name = f"chkpt_ep{episode_num:06d}"
        if is_final:
            base_name += "_final"

        if self.config.checkpoint_mode == "Overwrite Single Latest Checkpoint":
            return os.path.join(self.base_dir, "chkpt_latest")

        return os.path.join(self.base_dir, base_name)

    def _serialize_replay_buffer(self, replay_buffer_instance: Any) -> Optional[Dict[str, Any]]:
        from src.core.replay_buffer import ReplayBuffer, PrioritizedReplayBuffer

        if replay_buffer_instance is None:
            return None

        if isinstance(replay_buffer_instance, MARLReplayBuffer):
             return replay_buffer_instance.get_state()

        if type(replay_buffer_instance).__name__ == "RustPERBufferAdapter":
            state = replay_buffer_instance._buf.get_state()
            state["type"] = "per"
            return state

        if type(replay_buffer_instance).__name__ == "RustPERBuffer":
            state = replay_buffer_instance.get_state()
            state["type"] = "per"
            return state

        if isinstance(replay_buffer_instance, PrioritizedReplayBuffer):
            is_hybrid = getattr(replay_buffer_instance, "is_hybrid", False)

            # CRITICAL FIX: Handle Hybrid State dictionaries correctly
            if is_hybrid:
                state_shape_dict = {k: v.shape[1:] for k, v in replay_buffer_instance.states.items()}
                states_data = {k: v[:replay_buffer_instance.size] for k, v in replay_buffer_instance.states.items()}
                next_states_data = {k: v[:replay_buffer_instance.size] for k, v in replay_buffer_instance.next_states.items()}
            else:
                state_shape_dict = replay_buffer_instance.states.shape[1:]
                states_data = replay_buffer_instance.states[:replay_buffer_instance.size]
                next_states_data = replay_buffer_instance.next_states[:replay_buffer_instance.size]

            return {
                "type": "per", "capacity": replay_buffer_instance.capacity,
                "state_shape": state_shape_dict,
                "is_hybrid": is_hybrid,
                "ptr": replay_buffer_instance.ptr,
                "size": replay_buffer_instance.size,
                "per_config": {
                    "alpha": replay_buffer_instance.alpha, "beta": replay_buffer_instance.beta,
                    "beta_increment_per_sampling": replay_buffer_instance.beta_increment,
                    "priority_epsilon": replay_buffer_instance.priority_epsilon,
                    "max_priority_seen": replay_buffer_instance.max_priority_seen
                },
                "states": states_data,
                "actions": replay_buffer_instance.actions[:replay_buffer_instance.size],
                "rewards": replay_buffer_instance.rewards[:replay_buffer_instance.size],
                "next_states": next_states_data,
                "dones": replay_buffer_instance.dones[:replay_buffer_instance.size],
                "tree_array": replay_buffer_instance.tree.tree
            }
        elif isinstance(replay_buffer_instance, ReplayBuffer):
            return {"type": "uniform", "capacity": replay_buffer_instance.capacity, "ptr": replay_buffer_instance.ptr, "size": replay_buffer_instance.size, "states": replay_buffer_instance.states[:replay_buffer_instance.size]}

        raise CheckpointError(f"Unsupported replay buffer type for serialization: {type(replay_buffer_instance)}")

    def save_checkpoint(self, episode_num: int, agents: List[BaseAgent], replay_buffer_instance: Any, trainer_runtime_state: Dict[str, Any], is_final: bool = False):
        target_chkpt_dir = self._get_checkpoint_path_for_episode(episode_num, is_final)
        temp_dir_name = f"{os.path.basename(target_chkpt_dir)}_temp_{datetime.datetime.now().strftime('%f')}"
        temp_chkpt_dir = os.path.join(self.base_dir, temp_dir_name)
        os.makedirs(temp_chkpt_dir, exist_ok=True)

        try:
            agent_metadata = {"agents_info":[]}
            for i, agent in enumerate(agents):
                agent_id_for_file = f"agent_{i}"
                save_prefix = os.path.join(temp_chkpt_dir, agent_id_for_file)
                agent.save_state(save_prefix)
                pydantic_cfg_path = os.path.join(temp_chkpt_dir, f"{agent_id_for_file}_AgentConfig.json")
                with open(pydantic_cfg_path, 'w', encoding='utf-8') as f:
                    json.dump(agent.get_hyperparameters(), f, indent=2)
                agent_metadata["agents_info"].append({
                    "agent_idx_in_team": i, "agent_class_name": agent.__class__.__name__,
                    "pydantic_config_filename": os.path.basename(pydantic_cfg_path),
                    "weights_relative_path_or_prefix": agent_id_for_file
                })
            with open(os.path.join(temp_chkpt_dir, "agent_metadata.json"), 'w', encoding='utf-8') as f:
                json.dump(agent_metadata, f, indent=2)

            buffer_state = self._serialize_replay_buffer(replay_buffer_instance)
            if buffer_state is not None:
                if buffer_state.get('type') in['per', 'marl_numpy_dict']:
                     np.savez_compressed(os.path.join(temp_chkpt_dir, "replay_buffer.npz"), **buffer_state)
                else:
                     with open(os.path.join(temp_chkpt_dir, "replay_buffer.pkl"), 'wb') as f:
                        pickle.dump(buffer_state, f)

            trainer_metadata = {"checkpoint_protocol_version": "2.2", **trainer_runtime_state}
            with open(os.path.join(temp_chkpt_dir, "trainer_metadata.json"), 'w', encoding='utf-8') as f:
                json.dump(trainer_metadata, f, indent=2, default=robust_json_encoder)

            if os.path.exists(target_chkpt_dir):
                shutil.rmtree(target_chkpt_dir)
            shutil.move(temp_chkpt_dir, target_chkpt_dir)
            logger.info(f"Checkpoint saved to {os.path.basename(target_chkpt_dir)}")

        except Exception as e:
            if os.path.exists(temp_chkpt_dir):
                shutil.rmtree(temp_chkpt_dir)
            logger.error(f"Failed to save checkpoint at episode {episode_num}", exc_info=True)

    def load_checkpoint(self, checkpoint_dir: str) -> Dict[str, Any]:
        if not os.path.isdir(checkpoint_dir):
            raise CheckpointError(f"Checkpoint directory not found: {checkpoint_dir}")

        try:
            with open(os.path.join(checkpoint_dir, "trainer_metadata.json"), 'r', encoding='utf-8') as f:
                trainer_metadata = json.load(f)

            with open(os.path.join(checkpoint_dir, "agent_metadata.json"), 'r', encoding='utf-8') as f:
                agent_metadata = json.load(f)

            agent_file_load_paths_map = {}
            for agent_info in agent_metadata.get("agents_info",[]):
                idx = agent_info["agent_idx_in_team"]
                prefix = os.path.join(checkpoint_dir, agent_info["weights_relative_path_or_prefix"])
                agent_file_load_paths_map[idx] = prefix

            replay_buffer_state = None
            npz_path = os.path.join(checkpoint_dir, "replay_buffer.npz")
            pkl_path = os.path.join(checkpoint_dir, "replay_buffer.pkl")

            if os.path.exists(npz_path):
                with np.load(npz_path, allow_pickle=True) as data:
                    replay_buffer_state = {k: data[k] for k in data.files}
            elif os.path.exists(pkl_path):
                with open(pkl_path, 'rb') as f:
                    replay_buffer_state = pickle.load(f)

            return {
                "trainer_metadata": trainer_metadata,
                "agent_file_load_paths_map": agent_file_load_paths_map,
                "replay_buffer_state": replay_buffer_state
            }

        except Exception as e:
            raise CheckpointError(f"Failed to read checkpoint files in {checkpoint_dir}: {e}") from e
