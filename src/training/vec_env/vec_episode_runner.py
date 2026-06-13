import numpy as np
import tensorflow as tf
from src.core.base_agent_types import Experience

class VectorizedEpisodeRunner:
    def __init__(self, parallelism_manager, agents, replay_buffer, trainer_config, run_config_full):
        self.parallelism = parallelism_manager
        self.agents = agents
        self.agent = agents[0]
        self.num_agents = parallelism_manager.num_agents
        self.is_marl = self.num_agents > 1
        self.replay_buffer = replay_buffer
        self.n_envs = parallelism_manager.n_envs

        # N-step buffers — one per env so trajectories are never mixed.
        # Without this, raw 1-step rewards are stored but the training
        # target applies gamma^n, causing systematic Q-value underestimation.
        self._n_step_buffers = None
        agent_cfg = getattr(self.agent, "_cfg", {})
        n_step = int(agent_cfg.get("n_step", 1))
        gamma  = float(agent_cfg.get("gamma", 0.99))
        if n_step > 1 and not self.is_marl:
            try:
                from rldeck_engine import RustNStepBuffer  # type: ignore
                self._n_step_buffers = [
                    RustNStepBuffer(n=n_step, gamma=gamma)
                    for _ in range(self.n_envs)
                ]
                print(f"[VecEpisodeRunner] RustNStepBuffer x{self.n_envs} "
                      f"(n={n_step}, γ={gamma:.3f})")
            except ImportError:
                from src.core.n_step_transformer import NStepExperienceTransformer
                obs_shape = getattr(self.agent, "state_shape", (38,))
                self._n_step_buffers = [
                    NStepExperienceTransformer(n_step, gamma, obs_shape)
                    for _ in range(self.n_envs)
                ]
                print(f"[VecEpisodeRunner] Python NStepTransformer x{self.n_envs} "
                      f"(n={n_step}, γ={gamma:.3f})")

        if self.is_marl:
            self._episode_scores = np.zeros((self.n_envs, self.num_agents), dtype=np.float32)
        else:
            self._episode_scores = np.zeros(self.n_envs, dtype=np.float32)

        self._episode_steps = np.zeros(self.n_envs, dtype=np.int32)
        self._completed_episodes =[]

        if self.is_marl:
            self._prev_obs =[ob.copy() for ob in parallelism_manager.get_obs()]
        else:
            self._prev_obs = parallelism_manager.get_obs().copy()

    def collect_steps(self, n_steps, curr_length=3):
        self._completed_episodes.clear()
        total_experiences = 0
        for _ in range(n_steps):
            obs_batch = self._prev_obs
            actions = self._choose_actions_batched(obs_batch)
            step_results = self.parallelism.step(actions, curr_length)
            next_obs_batch = self.parallelism.get_obs()
            rewards = self.parallelism.get_rewards()
            dones = self.parallelism.get_dones()

            for i in range(self.n_envs):
                if self.is_marl:
                    g_state_curr = np.concatenate([obs_batch[a][i] for a in range(self.num_agents)])
                    g_state_next = np.concatenate([next_obs_batch[a][i] for a in range(self.num_agents)])
                    exp_dict = {"done": float(dones[i]), "global_states": g_state_curr, "next_global_states": g_state_next}
                    for a in range(self.num_agents):
                        exp_dict.update({
                            f"obs{a}": obs_batch[a][i].copy(), f"act{a}": int(actions[i, a]),
                            f"rew{a}": float(rewards[i, a]), f"next_obs{a}": next_obs_batch[a][i].copy()
                        })
                    self.replay_buffer.add(exp_dict)
                    total_experiences += 1

                    for a in range(self.num_agents):
                        self._episode_scores[i, a] += rewards[i, a]
                    self._episode_steps[i] += 1

                    if dones[i]:
                        self._completed_episodes.append({
                            'score_agent0': float(step_results[i].get('score_agent0', 0.0)),
                            'score_agent1': float(step_results[i].get('score_agent1', 0.0)),
                            'return_agent0': float(self._episode_scores[i, 0]),
                            'return_agent1': float(self._episode_scores[i, 1]),
                            'winner': step_results[i].get('winner', -1),
                            'steps': int(self._episode_steps[i]),
                            'termination_reason': step_results[i].get('term_reason', 'unknown'),
                            'seed': step_results[i].get('seed'),
                            'actions': step_results[i].get('actions'),
                            'states': step_results[i].get('states'),
                            'curriculum_start_length_worker': step_results[i].get('curriculum_start_length_worker', 3)
                        })
                        for a in range(self.num_agents):
                            self._episode_scores[i, a] = 0.0
                        self._episode_steps[i] = 0
                else:
                    raw_state      = obs_batch[i].copy()
                    raw_next_state = next_obs_batch[i].copy()
                    raw_action     = int(actions[i])
                    raw_reward     = float(rewards[i])
                    raw_done       = bool(dones[i])

                    if self._n_step_buffers is not None:
                        # Route through per-env n-step buffer
                        buf = self._n_step_buffers[i]
                        try:
                            # RustNStepBuffer API
                            exps = buf.process(
                                raw_state.flatten().tolist(), raw_action, raw_reward,
                                raw_next_state.flatten().tolist(), raw_done,
                            )
                            for exp_tuple in exps:
                                s, a, r, ns, d = exp_tuple
                                exp = Experience(
                                    state      = np.array(s,  dtype=np.float32).reshape(self.agent.state_shape),
                                    action     = int(a),
                                    reward     = float(r),
                                    next_state = np.array(ns, dtype=np.float32).reshape(self.agent.state_shape),
                                    done       = float(d),
                                )
                                self.replay_buffer.add(exp)
                                total_experiences += 1
                            if raw_done:
                                buf.reset()
                        except Exception:
                            # Fallback: Python NStepExperienceTransformer API
                            result = buf.process_step(
                                raw_state, raw_action, raw_reward,
                                raw_next_state, raw_done,
                            )
                            if result is not None:
                                exps = result if isinstance(result, list) else [result]
                                for exp in exps:
                                    self.replay_buffer.add(exp)
                                    total_experiences += 1
                            if raw_done:
                                buf.reset()
                    else:
                        # n_step=1: store directly, no buffer needed
                        exp = Experience(
                            state=raw_state, action=raw_action, reward=raw_reward,
                            next_state=raw_next_state, done=float(raw_done),
                        )
                        self.replay_buffer.add(exp)
                        total_experiences += 1

                    self._episode_scores[i] += rewards[i]
                    self._episode_steps[i] += 1
                    if dones[i]:
                        self._completed_episodes.append({
                            'score': float(step_results[i].get('score', 0.0)),
                            'return': float(self._episode_scores[i]),
                            'steps': int(self._episode_steps[i]),
                            'termination_reason': step_results[i].get('term_reason', 'unknown'),
                            'seed': step_results[i].get('seed'),
                            'actions': step_results[i].get('actions'),
                            'states': step_results[i].get('states'),
                            'curriculum_start_length_worker': step_results[i].get('curriculum_start_length_worker', 3)
                        })
                        self._episode_scores[i] = 0.0
                        self._episode_steps[i] = 0

            if self.is_marl:
                self._prev_obs =[ob.copy() for ob in next_obs_batch]
            else:
                self._prev_obs = next_obs_batch.copy()

        return total_experiences, list(self._completed_episodes)

    def _choose_actions_batched(self, obs_batch):
        if self.is_marl:
            actions = np.zeros((self.n_envs, self.num_agents), dtype=np.int32)
            # MADDPG is off-policy and uses Gumbel-Softmax exploration via choose_action
            for a in range(self.num_agents):
                for i in range(self.n_envs):
                    actions[i, a] = self.agent.choose_action(a, obs_batch[a][i], explore=True)
            return actions
        else:
            epsilon = getattr(self.agent.action_strategy, 'epsilon', 0.0) if hasattr(self.agent, 'action_strategy') else 0.0
            n = len(obs_batch)
            random_mask = np.random.random(n) < epsilon
            actions = np.zeros(n, dtype=np.int32)
            if random_mask.sum() > 0:
                actions[random_mask] = np.random.randint(0, self.agent.action_size, size=random_mask.sum())
            if (~random_mask).sum() > 0:
                greedy_obs = tf.convert_to_tensor(obs_batch[~random_mask], dtype=tf.float32)
                # FIX: Enable NoisyNets exploration in vectorized environments by setting training=True
                is_noisy = False
                try:
                    if hasattr(self.agent, 'config') and getattr(self.agent.config, 'noisy_layers', 0) > 0:
                        is_noisy = True
                    elif hasattr(self.agent, '_cfg') and int(self.agent._cfg.get('noisy_layers', 0)) > 0:
                        is_noisy = True
                except: pass

                model_output = self.agent.online_model(greedy_obs, training=is_noisy)
                q_values = model_output.get('q_values') if isinstance(model_output, dict) else model_output
                if hasattr(self.agent, 'action_strategy') and getattr(self.agent.action_strategy, 'z_atoms', None) is not None:
                    q_values = tf.reduce_sum(q_values * self.agent.action_strategy.z_atoms, axis=2)
                actions[~random_mask] = tf.argmax(q_values, axis=1).numpy().astype(np.int32)
            return actions
