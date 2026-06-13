import numpy as np
from .shared_memory_arrays import SharedNumpyArray
from .vec_env_worker import VecEnvWorker

class VectorizedEnvManager:
    def __init__(self, n_envs, env_config, ruleset_config, feature_config, obs_shape, seed_offset=42):
        self.n_envs = n_envs
        self.obs_shape = obs_shape
        self._obs_shm = SharedNumpyArray((n_envs, *obs_shape), np.float32)
        self._rew_shm = SharedNumpyArray((n_envs,), np.float32)
        self._don_shm = SharedNumpyArray((n_envs,), np.bool_)
        self.obs_batch = self._obs_shm.array
        self.rew_batch = self._rew_shm.array
        self.done_batch = self._don_shm.array
        self.workers =[]

        for i in range(n_envs):
            obs_slice = SharedNumpyArray(obs_shape, np.float32)
            rew_slice = SharedNumpyArray((1,), np.float32)
            don_slice = SharedNumpyArray((1,), np.bool_)
            worker = VecEnvWorker(i, env_config, ruleset_config, feature_config, obs_shape, obs_slice.name, rew_slice.name, don_slice.name, seed_offset)
            worker._obs_slice_shm = obs_slice
            worker._rew_slice_shm = rew_slice
            worker._don_slice_shm = don_slice
            worker._obs_view = obs_slice.array
            worker._rew_view = rew_slice.array
            worker._don_view = don_slice.array
            self.obs_batch[i] = obs_slice.array
            self.workers.append(worker)

    def get_obs(self):
        for i, w in enumerate(self.workers): self.obs_batch[i] = w._obs_view
        return self.obs_batch

    def step(self, actions, curr_length=3):
        for i, w in enumerate(self.workers): w.send_step(int(actions[i]), curr_length)
        results =[]
        for i, w in enumerate(self.workers):
            res = w.recv_step_result()
            self.obs_batch[i] = w._obs_view
            self.rew_batch[i] = w._rew_view[0]
            self.done_batch[i] = w._don_view[0]
            results.append(res)
        return results

    def get_rewards(self): return self.rew_batch.copy()
    def get_dones(self): return self.done_batch.copy()
    def reset_all(self):
        for w in self.workers: w.send_reset()
        for w in self.workers: w.recv_reset_result()
        self.get_obs()

    def request_render(self, worker_id=0): return self.workers[worker_id].request_render()
    def close(self):
        for w in self.workers: w.close()
        for w in self.workers:
            w._obs_slice_shm.close()
            w._rew_slice_shm.close()
            w._don_slice_shm.close()
        self._obs_shm.close()
        self._rew_shm.close()
        self._don_shm.close()
    def __del__(self):
        try: self.close()
        except: pass
