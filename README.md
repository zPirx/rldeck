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

## Algorithms and training

Five algorithms ship today: DDQN with prioritized replay, Rainbow, PPO,
MADDPG and QMIX. They cover off-policy, on-policy and multi-agent training.
The training stack adds curriculum learning with promotion and demotion
between stages, adaptive reward shaping, parallel environment collection,
checkpointing with resume-or-finetune and video capture of episodes.

Runs are configured through presets. A resolved run configuration exposes 49
parameters, from grid size and perception type down to replay buffer,
curriculum stages, parallelism and mixed precision. Parameters can be tuned
live: the trainer listens on an IPC channel while training, and both the UI
and the autopilot change hyperparameters mid-run without stopping it.

## Modularity

Every building block registers by string id in one of seven registries:
environments, agents, algorithms, rules, rulesets, feature extractors and
models. A new algorithm is a class with a `get_name()` that registers
itself, and the dynamic loader picks it up. Six perception extractors (body,
food, danger and opponent sensors, grid-as-image, attention input) and five
network builders (feedforward, attention, MARL actor and critic, QMIX) plug
together through the preset, so new combinations need configuration, not
code. The rule and ruleset registries exist for composable game mechanics;
today snake_v1 is the one registered ruleset and the rule catalogue is a
roadmap item.

## The autopilot

The agent operates the deck through 28 tools behind one gate: run control
(start, stop, resume-or-finetune), preset editing, run queries and
comparison, live hyperparameter tuning and interim summaries. It manages its
own context with evict, restore, pin and manifest tools, backed by the
agentkern engine with compaction and a token budget gauge. Consequential
actions pass confirmation gates, and its sessions survive restarts.

## Upcoming

The near-term work finishes the agentkern adoption: a context hygiene
service, a tool registry that generates the tool schemas from one source and
a contract seam that pins the engine's shapes across its two host apps.

After that comes the Experiment Intelligence layer, the defined heart of the
product. Every finished run gets a versioned analysis pipeline whose results
land in a run-features table, so "what did raising the learning rate do
across everything I tried" becomes a query. An analysis service serves a
human panel and the agent through identical calls. Findings live in a
knowledge base with provenance and confidence, failures cluster into
signatures and watchdogs monitor running trainings with change-point
detection, waking the agent only when something happens. The ceiling is the
active experimentation loop: the agent forms a hypothesis, proposes the next
run, analyzes the result and updates its knowledge, with a human approving
every structural step.

Further out: a rule catalogue for composable game mechanics (obstacles,
portals, fog of war, energy budgets), hyperparameter search with ASHA, PBT
and Bayesian optimization, and new gamemodes beyond the grid.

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
