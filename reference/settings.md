# Run configuration reference

Generated from `src/config/schema.py` (RunConfig). Regenerate after
schema changes; do not hand-edit.

49 parameters.

| Parameter | Type | Default | Description |
|---|---|---|---|
| `metadata.game_name` | str |  | The game engine to use (e.g. 'snake'). |
| `metadata.run_name_prefix` | Union | None | Prefix for output folder. |
| `metadata.user_description` | str | 'No description' | Human readable note. |
| `metadata.tags` | List |  | Search tags. |
| `metadata.random_seed` | Union | 42 | Global seed for reproducibility. |
| `metadata.continuation_mode` | Union | None |  |
| `game_setup.grid_size` | str | '10x10' |  |
| `game_setup.ruleset_settings.ruleset_id` | str |  | Registry ID of the ruleset. |
| `game_setup.renderer_settings` | Dict |  |  |
| `agent.type` | Literal | 'single' |  |
| `agent.algorithm` | str |  | Algorithm ID (e.g. 'dqn', 'ppo'). |
| `agent.network` | Union | None | ID reference to networks. |
| `agent.hyperparameters` | Dict |  |  |
| `agent.perception.type` | str |  | Registry ID of the extractor. |
| `agent.perception.params` | Dict |  |  |
| `training.num_episodes` | int | 1000 |  |
| `training.max_steps_per_episode` | Union | None |  |
| `training.train_frequency_steps` | int | 1 |  |
| `training.batch_size` | int | 64 |  |
| `training.min_buffer_for_training` | int | 1000 |  |
| `training.smoothing_window` | int | 100 |  |
| `training.summary_log_interval_episodes` | int | 100 |  |
| `training.replay_buffer.type` | Literal | 'uniform' |  |
| `training.replay_buffer.size` | int | 100000 |  |
| `training.curriculum.enabled` | bool | False |  |
| `training.curriculum.rolling_window` | int | 100 |  |
| `training.curriculum.promotion_window` | int | 50 |  |
| `training.curriculum.demotion_enabled` | bool | False |  |
| `training.curriculum.demotion_threshold_fraction` | float | 0.7 |  |
| `training.curriculum.log_stage_changes` | bool | True |  |
| `training.curriculum.stages.start_length` | int |  |  |
| `training.curriculum.stages.promotion_threshold` | float |  |  |
| `training.curriculum.stages.description` | str | '' |  |
| `training.parallelism.enabled` | bool | False |  |
| `training.parallelism.num_envs` | int | 8 |  |
| `training.parallelism.steps_per_collect` | int | 256 |  |
| `training.checkpointing.checkpoint_mode` | Literal | 'Keep All (Numbered Folders)' |  |
| `training.checkpointing.save_final_checkpoint` | bool | True |  |
| `training.checkpointing.save_interim_checkpoints` | bool | False |  |
| `training.checkpointing.checkpoint_interval_episodes` | int | 500 |  |
| `training.output.save_final_outputs` | bool | True |  |
| `training.output.save_interim_outputs` | bool | False |  |
| `training.output.video_saving_params` | Dict |  |  |
| `training.output.base_dir` | str | 'output' |  |
| `training.ipc_port` | Union | None |  |
| `training.device` | Literal | 'auto' |  |
| `training.mixed_precision` | bool | False |  |
| `networks.builder` | str |  | Registry ID of the model builder. |
| `internal_resolved_output_dir` | Union | None |  |
