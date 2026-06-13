import numpy as np
from multiprocessing import Process, connection
from typing import Dict, Any, Tuple, List

CMD_STEP = 0
CMD_RESET = 1
CMD_CLOSE = 2
CMD_RENDER = 3

def _worker_fn(worker_id, env_config, ruleset_config, feature_config, obs_shm_name, obs_shape, rew_shm_name, don_shm_name, conn, seed_offset):
    import os
    os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
    os.environ['CUDA_VISIBLE_DEVICES'] = '-1'

    from multiprocessing.shared_memory import SharedMemory
    from src.engine.environments.grid_world.grid_world_env import GridWorldEnv
    from src.engine.features.composed_feature_extractor import ComposedFeatureExtractor
    from src.core.component_registry import FEATURE_EXTRACTOR_REGISTRY

    import src.engine.environments.grid_world.grid_world_env
    import src.engine.rulesets.snake.snake_ruleset
    import src.engine.features.danger_sensor.extractor
    import src.engine.features.food_sensor.extractor
    import src.engine.features.body_sensor.extractor
    import src.engine.features.scaling_wrapper_extractor
    import src.engine.features.grid_as_image_extractor
    import src.engine.rules.food_spawner

    obs_shm = SharedMemory(name=obs_shm_name, create=False)
    rew_shm = SharedMemory(name=rew_shm_name, create=False)
    don_shm = SharedMemory(name=don_shm_name, create=False)

    obs_arr = np.ndarray(obs_shape, dtype=np.float32, buffer=obs_shm.buf)
    rew_arr = np.ndarray((1,), dtype=np.float32, buffer=rew_shm.buf)
    don_arr = np.ndarray((1,), dtype=np.bool_, buffer=don_shm.buf)

    env = GridWorldEnv(env_config, ruleset_config, [])

    w, h = env_config['grid_w'], env_config['grid_h']
    env_params = {'grid_w': w, 'grid_h': h, 'num_agents': 1}

    extractor_blocks =[]
    for fe_cfg in feature_config:
        fe_type = fe_cfg['type']
        ExtractorClass = FEATURE_EXTRACTOR_REGISTRY.get(fe_type)
        block = ExtractorClass(env_params=env_params, ruleset_params=ruleset_config, config=fe_cfg)
        extractor_blocks.append(block)

    feature_extractor = ComposedFeatureExtractor(extractor_blocks)

    base_seed = seed_offset + worker_id * 1000
    active_curr_len = ruleset_config.get("curriculum_start_length", 3)
    if hasattr(env, 'ruleset') and hasattr(env.ruleset, 'set_curriculum_start_length'):
        env.ruleset.set_curriculum_start_length(active_curr_len)
    raw_obs_list, _ = env.reset(seed=base_seed)
    obs_arr[:] = feature_extractor.extract(raw_obs_list[0], agent_idx=0)
    conn.send(('ready', None))

    episode_count = 0
    current_seed = base_seed
    current_actions = []
    current_states = [env.ruleset.get_render_state()]
    # Track the length this specific episode started with
    episode_start_len = active_curr_len
    while True:
        cmd, payload = conn.recv()
        if cmd == CMD_CLOSE:
            break
        elif cmd == CMD_RESET:
            episode_count += 1
            current_seed = base_seed + episode_count
            current_actions =[]
            # Use the length provided in the reset command or default
            episode_start_len = active_curr_len
            raw_obs_list, _ = env.reset(seed=current_seed)
            current_states = [env.ruleset.get_render_state()]
            obs_arr[:] = feature_extractor.extract(raw_obs_list[0], agent_idx=0)
            rew_arr[0] = 0.0
            don_arr[0] = False
            conn.send(('ready', None))
        elif cmd == CMD_STEP:
            action, curr_len = payload
            if hasattr(env, 'ruleset') and hasattr(env.ruleset, 'set_curriculum_start_length'):
                env.ruleset.set_curriculum_start_length(curr_len)
            current_actions.append(int(action))
            next_raw_obs_list, rewards, term_dict, trunc_dict, info = env.step([action])
            current_states.append(env.ruleset.get_render_state())
            done = term_dict.get('__all__', False) or trunc_dict.get('__all__', False)
            obs_arr[:] = feature_extractor.extract(next_raw_obs_list[0], agent_idx=0)
            rew_arr[0] = float(rewards[0])
            don_arr[0] = done

            step_data = {
                'done': done,
                'score': info.get(0, {}).get('score', 0),
                'term_reason': info.get('__all__', {}).get('termination_reason', 'unknown')
            }
            if done:
                step_data['seed'] = current_seed
                step_data['actions'] = current_actions
                step_data['states'] = current_states
                # CRITICAL: Use the length the episode actually STARTED with
                step_data['curriculum_start_length_worker'] = episode_start_len

            conn.send(('step_done', step_data))

            if done:
                episode_count += 1
                current_seed = base_seed + episode_count
                current_actions =[]
                # Update the tracker for the NEW episode starting now
                episode_start_len = curr_len
                raw_obs_list, _ = env.reset(seed=current_seed)
                current_states = [env.ruleset.get_render_state()]
                obs_arr[:] = feature_extractor.extract(raw_obs_list[0], agent_idx=0)
        elif cmd == CMD_RENDER:
            try: conn.send(('render', env.ruleset.get_render_state()))
            except: conn.send(('render', None))

    obs_shm.close(); rew_shm.close(); don_shm.close()
    env.close(); conn.close()

class VecEnvWorker:
    def __init__(self, worker_id, env_config, ruleset_config, feature_config, obs_shape, obs_shm_name, rew_shm_name, don_shm_name, seed_offset=42):
        self.worker_id = worker_id
        self.parent_conn, child_conn = __import__('multiprocessing').Pipe()
        self.process = Process(target=_worker_fn, args=(worker_id, env_config, ruleset_config, feature_config, obs_shm_name, obs_shape, rew_shm_name, don_shm_name, child_conn, seed_offset), daemon=True)
        self.process.start()
        child_conn.close()
        msg, _ = self.parent_conn.recv()
        assert msg == 'ready'

    def send_step(self, action, curr_length=3): self.parent_conn.send((CMD_STEP, (action, curr_length)))
    def send_reset(self): self.parent_conn.send((CMD_RESET, None))
    def recv_step_result(self, timeout=10.0):
        if not self.parent_conn.poll(timeout): raise TimeoutError(f"Worker {self.worker_id} timed out")
        msg, payload = self.parent_conn.recv()
        return payload
    def recv_reset_result(self): msg, _ = self.parent_conn.recv()
    def request_render(self):
        self.parent_conn.send((CMD_RENDER, None))
        _, payload = self.parent_conn.recv()
        return payload
    def close(self):
        try:
            self.parent_conn.send((CMD_CLOSE, None))
            self.process.join(timeout=2.0)
            if self.process.is_alive(): self.process.terminate()
        except: pass
        finally: self.parent_conn.close()
