# rldeck

RL training and experiment deck. A desktop lab that trains reinforcement
learning agents, streams them live and turns finished runs into knowledge.

![rldeck](media/rldeck2.jpeg)

## What it is

rldeck trains RL agents on grid games, renders the metrics live in a browser
UI and keeps every run queryable. A Python backend (FastAPI) owns the training
stack, a React frontend projects it and a Rust engine (PyO3) runs the
environments at speed. A local llama.cpp model drives an autopilot agent that
operates the deck through the same tools a human clicks.

The thesis in one line: a training run is raw material and the product is
knowledge. Hours of compute produce gigabytes of episodes, and the value is
the small set of facts a human or an agent can act on afterwards.

## What works today

The training stack runs off- and on-policy algorithms, MARL, curriculum and
adaptive reward shaping, with checkpoints, metrics and full determinism under
one seed across Python, Rust and TensorFlow. The autopilot serves an SSE tool
loop with 28 tools behind one gate, confirmation gates and guardrails, and its
sessions survive restarts. The context spine gives the agent compaction,
eviction, pinning and a budget gauge, served by the agentkern engine. The
frontend carries the preset studio, the run gallery, live plots and the
context panel.

## What is not implemented yet

The agentkern adoption is not complete. The engine is installed editable from
the craftwerk tree and the core imports run through it, but the hygiene
service and the tool registry are still owed, context sweeps stay off until
they land and the cross-repo contract seam follows after.

The Experiment Intelligence layer exists as a concept doc, not as code. The
run-features table, the versioned analysis pipeline, the analysis service
with its panel, cross-run analysis, the knowledge base, the watchdogs, the
approval queue and the active experimentation loop are Phases 3 to 6 of the
roadmap. Rulesets, hyperparameter search (ASHA, PBT and BO) and new gamemodes
follow as Phases 7 to 9. `docs/ROADMAP_V3.md` holds the full build order and
`docs/concepts/experiment-intelligence.md` holds the design.

## Workflow

Development follows the [werkguide](https://github.com/zPirx/werkguide)
workflow. Every session starts with `./session_start.sh`, which asserts the
project's claimed state against the repository before any new work begins.
The working agreement lives in `docs/READ_FIRST.md`.

## AI use

This code is AI-drafted but human-directed and human-verified from the
concept phase through every single step, including testing and checking the
code comments. No agent tools like Claude Code or Codex are involved. Every
step is executed manually by me and every result is checked and thoroughly
tested. The workflow I follow is documented in full at
https://github.com/zPirx/werkguide so the reader has a transparent view of
the process. Full policy:
https://github.com/zPirx/werkguide/blob/main/AI_POLICY.md
