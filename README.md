# rldeck

RL training and experiment deck. A desktop lab that trains reinforcement
learning agents, streams them live and turns finished runs into knowledge.

![rldeck](media/rldeck.png)

## What it is

rldeck is a workbench for training reinforcement learning agents on grid games, starting with Snake. You start a training run in the browser, watch the agent learn live and later compare it with earlier runs, since rldeck stores the results of each run and lets you search them.

An integrated agent on a local llama.cpp model works alongside you. It reviews the results while training is still running and adjusts the hyperparameters live, using the same tools as the browser interface.

The training runs in a Python backend built on FastAPI and TensorFlow, with DDQN, Rainbow and PPO. The Snake environment is written in Rust (`rldeck_engine/`) and connected through PyO3, so many games can run in parallel. One seed reproduces a run exactly across Python, Rust and TensorFlow. A two-player Snake with MADDPG and QMIX is built and still being tested.

## Screenshots

**Preset Studio** - game, rewards and perception settings beside the preset's YAML.

![Preset Studio](media/rldeck_2.png)

| Context budget | Settings | Autopilot |
|:-:|:-:|:-:|
| <img src="media/rldeck_3.png" alt="Context budget of the autopilot" height="320"> | <img src="media/rldeck_4.png" alt="Settings" height="320"> | <img src="media/rldeck_5.png" alt="Autopilot chat and training controls" height="320"> |

## Algorithms

| Algorithm  | Type                            | Agents | Highlights                              |
|------------|---------------------------------|--------|-----------------------------------------|
| DDQN + PER | off-policy, value-based         | single | double Q-targets, prioritized replay    |
| Rainbow    | off-policy, value-based         | single | dueling, noisy nets, C51 distributional |
| PPO        | on-policy, policy-gradient      | single | clipped policy optimization             |
| MADDPG     | off-policy, actor-critic        | multi, experimental  | centralized critic, decentralized actors|
| QMIX       | off-policy, value factorization | multi, experimental  | monotonic mixing network                |

## Training features

- Curriculum learning with promotion and demotion between stages
- Adaptive reward shaping during training
- Parallel environment collection (vectorized Rust envs)
- Live hyperparameter tuning over IPC while a run is active, by UI or agent
- Checkpointing with resume-or-finetune, lineage tracked per run
- Video capture of episodes, interim and final summaries
- Deterministic runs: one seed spans Python, Rust and TensorFlow
- 49 resolved parameters per run - full list in
  [reference/settings.md](reference/settings.md)

## Modularity

Every building block registers by string id and the preset selects which
ones a run uses, so a new combination is a preset edit. A new algorithm is a
class with a `get_name()` that registers itself; the dynamic loader picks it
up.

| Registry          | Registered today                                        |
|-------------------|---------------------------------------------------------|
| ALGORITHM         | ddqn_per, rainbow, ppo, maddpg, qmix                    |
| MODEL             | feedforward, attention, marl_actor, marl_critic, qmix   |
| FEATURE_EXTRACTOR | body, food, danger, opponent sensors; grid-as-image; attention input |
| ENVIRONMENT       | grid_world_v1, rust_snake_v1                            |
| RULESET           | snake_v1                                                |
| RULE              | food_spawner (full catalogue: roadmap phase 7)          |
| AGENT             | one wrapper per algorithm family                        |

## The autopilot

28 tools behind one gate. Consequential actions pass a confirmation gate.
Context management is served by the [agentkern](https://github.com/zPirx/agentkern) engine (compaction, eviction,
token budget).

| Group        | Tools                                                              |
|--------------|--------------------------------------------------------------------|
| Run control  | start_run, stop_run, resume_or_finetune_run, delete_run            |
| Live tuning  | update_live_hyperparameter, request_interim_summary                |
| Run queries  | find_training_runs, get_run_details, get_run_summary, compare_training_runs, get_status, get_training_log, get_event_log |
| Presets      | list_presets, get_preset, create_preset, delete_preset, list_parameters, update_parameter |
| Context      | evict, restore, pin, unpin, recall_turn, get_context_status, context_manifest |
| Self         | get_system_prompt, update_system_prompt                            |

## Roadmap

Extracted from the working roadmap, synced by hand.

- Full [agentkern](https://github.com/zPirx/agentkern) adoption: context
  hygiene service, tool registry, contract seam
- run-features table + versioned run-end analysis pipeline
- Analysis panel + analysis tools for the agent
- Cross-run analysis: ablation, correlation, parameter impact
- Sandbox: path jail, secret redaction, action log
- Findings knowledge base + failure clustering
- Watchdogs: change-point detection, early kill (watchdog-actuated)
- Approvals queue + deferred notes for the next run
- Hypothesis register + LLMPresetGenerator wiring
- Hyperparameter search: ASHA, PBT, BO
- TabFM ranker integration
- New rulesets: obstacles, portals, fog of war, energy
- New gamemodes: Tron, Pacman
- Non-grid games (CartPole)
- Skill store for the agent

## Install

Requires Python 3.12, Rust (cargo) and node. Training runs on the CPU; an
NVIDIA GPU with its driver makes it much faster.

With [uv](https://docs.astral.sh/uv/):

```
git clone https://github.com/zPirx/rldeck.git
cd rldeck
uv sync                  # CPU
uv sync --extra gpu      # NVIDIA GPU, pulls CUDA from PyPI
cd frontend && npm install && cd ..
./run_deck.sh             # --gpu for the NVIDIA GPU; run_deck.bat on Windows (CPU)
```

`uv sync` also compiles the Rust engine. With pip instead:

```
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt     # the exact versions of uv.lock
pip install -e ".[gpu]"             # or: pip install -e .
```

TensorFlow 2.16.1 does not find the CUDA libraries pip installs by itself.
`run_deck.sh --gpu` sources `cuda_env.sh`, which puts them on
`LD_LIBRARY_PATH`; source it yourself when you train outside `run_deck.sh`.

`run_deck.sh` launches the backend on :8000 and the frontend on :5173. The
autopilot expects a llama.cpp server, which the backend manages as a
subprocess.

## Documentation

- [reference/settings.md](reference/settings.md) - all run parameters,
  generated from the config schema

## Workflow

Development follows the [werkguide](https://github.com/zPirx/werkguide)
workflow: every change ships as a dry-run-gated patch, every session starts
with a reconcile script that asserts the project's claimed state against
disk and every session ends with a handoff note.


## License

MIT, see [LICENSE](LICENSE).

## AI policy

The code here is drafted by AI and directed and verified by me, with no autonomous agents or agent swarms. The full policy, including how to contribute with AI, is in [AI_POLICY.md](AI_POLICY.md).
