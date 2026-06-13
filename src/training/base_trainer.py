# src/training/base_trainer.py
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, List
import threading
import socket
import select
import json
import logging
import time

logger = logging.getLogger(__name__)

DEFAULT_IPC_PORT = 61115

class IPCListenerThread(threading.Thread):
    def __init__(self, port: int, trainer_ref: 'BaseTrainer', stop_event: threading.Event):
        super().__init__(daemon=True, name=f"IPCListenerThread_Port{port}")
        self.port = port
        self.trainer = trainer_ref
        self.stop_event = stop_event
        self.server_socket: Optional[socket.socket] = None

    def run(self):
        import psutil
        import time
        try:
            for conn in psutil.net_connections():
                if conn.laddr.port == self.port:
                    try:
                        p = psutil.Process(conn.pid)
                        p.kill()
                        p.wait(timeout=1)
                    except: pass
        except: pass

        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind(('localhost', self.port))
            self.server_socket.listen(1)
            self.server_socket.settimeout(1.0)
            while not self.stop_event.is_set():
                try:
                    ready, _, _ = select.select([self.server_socket], [],[], 0.2)
                    if not ready: continue
                    conn, _ = self.server_socket.accept()
                    with conn:
                        data = conn.recv(1024)
                        if not data: continue
                        cmd_data = json.loads(data.decode('utf-8'))
                        self.trainer.handle_ipc_command(cmd_data)
                except socket.timeout: continue
                except Exception as e: logger.debug(f"IPC Loop Error: {e}")
        except OSError as e: logger.critical(f"TrainerIPC BIND ERROR: {e}")
        finally:
            if self.server_socket: self.server_socket.close()

class BaseTrainer(ABC):
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.ipc_stop_event = threading.Event()
        self.ipc_listener_thread: Optional[IPCListenerThread] = None
        self.REQUEST_STOP_GRACEFUL_IPC = False
        self.finish_on_next_high_score = False
        self.current_episode_num = 0
        self.trainer_config = None

    def _setup_ipc_listener(self, port: Optional[int]):
        target_port = port or DEFAULT_IPC_PORT
        if target_port > 0:
            self.ipc_listener_thread = IPCListenerThread(target_port, self, self.ipc_stop_event)
            self.ipc_listener_thread.start()

    def handle_ipc_command(self, cmd_data: Dict[str, Any]):
        cmd, val = cmd_data.get("command"), cmd_data.get("value")

        if cmd == "set_episodes" and val is not None:
            if self.trainer_config:
                new_val = int(float(val))
                self.trainer_config.num_episodes = max(self.current_episode_num + 1, new_val)
        elif cmd == "set_finish_on_high_score" and isinstance(val, bool):
            self.finish_on_next_high_score = val
        elif cmd == "request_stop_graceful":
            self.REQUEST_STOP_GRACEFUL_IPC = True
        elif cmd == "update_live_hyperparameter":
            target = cmd_data.get("target")
            if target and val is not None:
                self._apply_live_hyperparameter_update(target, val)

    def _apply_live_hyperparameter_update(self, target: str, value: Any):
        agents = getattr(self, "agents",[])
        env = getattr(self, "environment", None)
        logger.info(f"Live IPC Update: {target} = {value}")

        if target == "learning_rate":
            for agent in agents:
                if hasattr(agent, "optimizer") and agent.optimizer is not None:
                    agent.optimizer.learning_rate.assign(value)
                if hasattr(agent, "actor_optimizers"):
                    for opt in agent.actor_optimizers: opt.learning_rate.assign(value)
                if hasattr(agent, "critic_optimizers"):
                    for opt in agent.critic_optimizers: opt.learning_rate.assign(value)
        elif target == "epsilon":
            for agent in agents:
                if hasattr(agent, "action_strategy") and hasattr(agent.action_strategy, "epsilon"):
                    agent.action_strategy.epsilon = value
                elif hasattr(agent, "epsilon"): agent.epsilon = value
        elif target == "epsilon_decay_rate":
            for agent in agents:
                if hasattr(agent, "action_strategy") and hasattr(agent.action_strategy, "epsilon_decay_rate"):
                    agent.action_strategy.epsilon_decay_rate = float(value)
                elif hasattr(agent, "epsilon_decay_rate"): agent.epsilon_decay_rate = float(value)
        elif target == "gamma":
            for agent in agents:
                if hasattr(agent, "config"): agent.config.gamma = value
        elif target == "train_frequency_steps":
            if self.trainer_config: self.trainer_config.train_frequency_steps = int(float(value))
        elif target == "max_steps_per_episode":
            if self.trainer_config: self.trainer_config.max_steps_per_episode = int(float(value))
        elif target == "save_interim_outputs":
            if hasattr(self, "output_manager"):
                self.output_manager.save_interim = bool(value)
                logger.info(f"[system] Interim summaries auto-saving {'enabled' if value else 'disabled'}.")
        elif target == "request_save_summary":
            if hasattr(self, "output_manager") and hasattr(self, "metrics_manager"):
                trainer_data = {
                    "current_episode_num": self.current_episode_num,
                    "timestamp_start_abs": getattr(self, "start_time", time.time()),
                    "total_env_steps": getattr(self, "total_env_steps", 0),
                    "total_train_updates": getattr(self, "total_train_updates", 0),
                    "timestamp_end_abs": time.time(),
                    "final_termination_code": "manual_save"
                }
                components = {"agents": getattr(self, "agents",[]), "env": getattr(self, "environment", None), "fe": getattr(self, "feature_extractors",[])}
                self.output_manager.generate_and_save_summary(True, self.metrics_manager, trainer_data, components, force=True)
                logger.info("[system] Interim summary saved manually.")
        elif target == "summary_log_interval_episodes":
            if self.trainer_config: self.trainer_config.summary_log_interval_episodes = int(float(value))
        elif target == "n_step":
            new_n_step = int(float(value))
            for agent in agents:
                if hasattr(agent, "config"): agent.config.n_step = new_n_step
                if hasattr(agent, "n_step_transformer"):
                    if new_n_step > 1:
                        from src.core.n_step_transformer import NStepExperienceTransformer
                        agent.n_step_transformer = NStepExperienceTransformer(n_step=new_n_step, gamma=agent.config.gamma, state_shape=agent.state_shape)
                    else:
                        agent.n_step_transformer = None
        elif target == "curriculum_stage":
            if hasattr(self, 'curriculum_manager'):
                val_int = int(float(value))
                if val_int < 0:
                    self.curriculum_manager.config.enabled = False
                    logger.info("Curriculum Learning Disabled via Live Tuning.")
                else:
                    self.curriculum_manager.config.enabled = True
                    self.curriculum_manager._current_stage_idx = min(val_int, self.curriculum_manager.num_stages - 1)
                    logger.info(f"Curriculum Stage overridden to {self.curriculum_manager._current_stage_idx}.")
        elif target == "terminal_rewards_only":
            if env and hasattr(env, "ruleset"):
                env.ruleset.config[target] = bool(int(float(value)))
        elif target.startswith("reward_") or target in ("max_steps_food_factor", "reward_survival_scaling"):
            if env and hasattr(env, "ruleset"):
                env.ruleset.config[target] = float(value)

    def _cleanup_ipc(self):
        if self.ipc_listener_thread:
            self.ipc_stop_event.set()
            self.ipc_listener_thread.join(1.0)

    @abstractmethod
    def train(self, resume_checkpoint_data: Optional[Dict[str, Any]] = None): pass
    @abstractmethod
    def _setup_buffer_and_agents(self) -> None: pass
