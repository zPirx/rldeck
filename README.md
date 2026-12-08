# rldeck

RL training and experiment deck. A desktop lab that trains reinforcement
learning agents, streams them live and turns finished runs into knowledge.

![rldeck](media/rldeck2.jpeg)

## What it is

rldeck trains RL agents on grid games, renders training live in a browser UI
and keeps every run queryable. A Python backend (FastAPI) owns the training
stack, a React frontend projects it and a Rust engine (PyO3) runs the
environments at speed. One seed reproduces a run deterministically across
Python, Rust and TensorFlow. A local llama.cpp model drives an autopilot
agent that operates the deck through the same tools a human clicks.

The thesis in one line: a training run is raw material and the product is
knowledge. Hours of compute produce gigabytes of episodes, and the value is
the small set of facts a human or an agent can act on afterwards.

## Algorithms

| Algorithm  | Type                            | Agents | Highlights                              |
|------------|---------------------------------|--------|-----------------------------------------|
| DDQN + PER | off-policy, value-based         | single | double Q-targets, prioritized replay    |
| Rainbow    | off-policy, value-based         | single | dueling, noisy nets, C51 distributional |
| PPO        | on-policy, policy-gradient      | single | clipped policy optimization             |
| MADDPG     | off-policy, actor-critic        | multi  | centralized critic, decentralized actors|
| QMIX       | off-policy, value factorization | multi  | monotonic mixing network                |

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
Context management is served by the [agentkern](https://github.com/zPirx/craftwerk) engine (compaction, eviction,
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

- Full [agentkern](https://github.com/zPirx/craftwerk) adoption: context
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

Requires Python 3.11+, Rust (for the engine), node and a CUDA-capable GPU
for TensorFlow training.

```
git clone https://github.com/zPirx/rldeck.git
cd rldeck
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
maturin develop --release
cd frontend && npm install && cd ..
./start.sh
```

`start.sh` launches the backend on :8000 and the frontend on :5173. The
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

## AI use

This code is AI-drafted but human-directed and human-verified from the
concept phase through every single step, including testing and checking the
code comments. No agent tools like Claude Code or Codex are involved. Every
step is executed manually by me and every result is checked and thoroughly
tested. The workflow I follow is documented in full at
https://github.com/zPirx/werkguide so the reader has a transparent view of
the process. Full policy:
https://github.com/zPirx/werkguide/blob/main/AI_POLICY.md

## License

AGPL-3.0-only, see [LICENSE](LICENSE).

Copyright (C) 2026 zPirx.

Section 13 is the operative clause. rldeck is a network service. If you run a
modified version and let other people reach it over a network, you must offer
them the source of your modifications.

Commercial licensing: a license without the AGPL terms is available. Write to
zpirx.dev@proton.me.

## AI policy

The code here is drafted by AI and directed and verified by me, with no autonomous agents or agent swarms. The full policy, including how to contribute with AI, is in [AI_POLICY.md](AI_POLICY.md).
