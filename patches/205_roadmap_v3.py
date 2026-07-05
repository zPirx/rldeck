#!/usr/bin/env python3
"""205: ROADMAP V2 -> V3. Freeze V2 verbatim to legacy; write V3 (~360 lines):
Phase-2/H4/196-204 into Baseline, s8 re-sequenced (194/195 frontier), s9 live-only."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
V2 = ROOT / "docs/ROADMAP_V2.md"
V3 = ROOT / "docs/ROADMAP_V3.md"
FROZEN = ROOT / "docs/legacy/roadmaps/ROADMAP_V2.md"
DRY = "--dry-run" in sys.argv

BODY = """<!-- The active roadmap (V3). Edited mid-phase by merge-patch, rewritten only
     at a version bump. grep "^## " for the section map. A roadmap is a CLAIM
     until verified - every session runs session_start.sh (s11) first. ASCII-only.
     V3 supersedes V2 (frozen in docs/legacy/roadmaps/) at the 2026-07-05 cut:
     Phase 2 SHIPPED, H4 agentkern adoption LANDED (192-193), session 196-204
     hygiene. Companions: READ_FIRST.md - docs/concepts/*.md (grepped via the
     baton's CONCEPTS field, never pasted) - patches/README_patches.md. -->

# RLDeck - ROADMAP V3

**Baseline committed through patch 204.** **Frontier = Phase 2: finish agentkern
adoption (194 hygiene service + 195 registry)** - sweeps are OFF since 192 (whale
exposure, overdue). Then the contract seam (cross-repo), then Experiment
Intelligence (Phases 3-6), the defined heart of rldeck's value.

---

## 0. CONSTITUTION (never superseded)

**0.1 - The unit of truth is the RUN.** run_id binds presets, findings, lineage
(parent_run_id), features, watchdog events. Run = snapshot; resume_or_finetune =
restore-and-fork. No parallel snapshot system.

**0.2 - Append-only where reversibility is free:** (a) autopilot conversation
context (reversible compaction/curation), (b) action + findings log. Models are
governed by run/checkpoint lineage. metrics_raw.jsonl append-only per episode.

**0.3 - One gate.** Every tool routes through AutopilotManager.execute_tool
(-> agentkern ToolRegistry.execute at 195). Write tools path-scoped
(presets/ + workspace/).

**0.4 - Agent PROPOSES, human ENACTS** for self-governance: system prompt,
authored tools/skills, structural proposals, watchdog/experiment ACTIONS.

**0.5 - Findings are facts about a run, never standing verdicts.** Bound to
run_id, provenance + confidence, superseded not mutated. Unify
conflict_evaluator + summaries, never replace.

**0.6 - Cheap verify.** session_start.sh never imports TF / touches GPU /
launches training. Lint lives in ./lint.sh (198), not the ritual.

**0.7 - Compute is free; STANDING context is the only scarce resource.**
Spike-then-collapse allowed; "do not let big data LINGER." Hygiene is a
first-class agent capability.

---

## 1. ARCHITECTURE INVARIANTS

| Layer | Path | Truth |
|---|---|---|
| Core ML | src/ | Python |
| Rust engine | rldeck_engine/ (PyO3, maturin) | cargo crate |
| Backend | apps/rldeck/api/ (FastAPI REST+WS+SSE) | uvicorn :8000 |
| Frontend | frontend/src/ (React/Vite :5173) | built bundle |
| Autopilot host | services/autopilot_manager.py + routers/autopilot.py + services/autopilot_codec.py | one execute_tool gate |
| Context ENGINE | ~/Progs/craftwerk/agentkern/ (-e installed, H4) | craftwerk working tree |
| Run persistence | data/db/metadata.db | sqlite |
| Autopilot store | data/db/autopilot_store.db (AGENTKERN_DB_PATH seam, main.py) | agentkern schema v31 |
| Run artifacts | output/<run_id>/ | summaries, metrics_raw.jsonl, checkpoints |

- Component registry (src/core/component_registry.py); pydantic RunConfig +
  YAML presets (_base_preset, preset_manager).
- IPC :61115 (set_episodes, request_stop_graceful, update_live_hyperparameter).
- Proactive seam = metrics_ws.py:152 (watchdog trigger, Phase 5).
- llama.cpp on :8080, backend-managed subprocess (routers/llm.py).
- Tri-language green; one seed -> Rust+TF+numpy deterministic.
- Launchers: start.sh / stop.sh (200; convention: run.sh = product,
  start/stop.sh = dev servers).
- (HARD) -e COUPLING: any craftwerk agentkern edit changes rldeck's RUNNING
  behavior instantly; verified-state half-life = one craftwerk commit. Shared
  shape changes need a consumer grep in BOTH trees. Pinning at repo-split.

---

## 2. SETTLED DECISIONS (do not revisit)

- Workflow ported from dev-center: heredoc patches, TWO-PASTE DRY-RUN GATE
  (READ_FIRST 201/201b), .bak guard, verdict glyphs, five checkout artifacts.
- Sessions spine-backed (Option 1); cross-session sharing via KB only.
- Analysis: one service, two clients (panel == agent tools).
- Numbers -> statistics; embeddings only over textual KB; provenance =
  relational lineage. (Deep model: sota-methods.md s3.)
- Context Management = ONE merged Workshop panel (052-053).
- Session-start docs live under docs/; TUI frozen.
- Roadmaps are PER-REPO; only shared plan docs duplicated.
- Concepts are GREPPED via the baton's CONCEPTS field, never pasted whole;
  every baton MUST list its load-bearing concepts (settled 205).
- SINGLE-SOURCE concepts (shared model craftwerk-side, rldeck = host notes +
  link) DECIDED but BLOCKED on craftwerk docs/ backup (gitignored, zero backup).
- agentkern engine name CLOSED; repo-split + pinning when API stops moving.

---

## 3. CONCEPT LEDGER (grep on demand; staleness-stamped)

| Concept | Covers | Status |
|---|---|---|
| experiment-intelligence.md | runs->knowledge: data model, pipeline, watchdogs, KB, active loop | claim until Phases 3-6 |
| sota-methods.md | ASHA/PBT/BO+TabFM contract, CPD watchdogs, 3-layer split, context ladder, 194 design, twin-host replay CI | WRITTEN 203 |
| context-management.md | fold/evict/manifest model + H4 note (engine=agentkern, live anchors, sweeps-off) | UPDATED 204; deep model = craftwerk's edition |
| engineering-lessons.md | probe-first, one-algorithm, scars | owed (seed = s6 below) |
| autopilot-architecture.md | loop, gate, tools, guardrails, proactive seam | owed |
| ruleset-system.md | rules vs gamemodes, adapt loop | owed (Phase 7) |

---

## 4. BASELINE LEDGER (built - do NOT rebuild, refine)

**agentkern adoption H4 (192-193) + verification (196-204):** fork core DELETED;
-e agentkern (deps=[]); imports on agentkern.store_*/session_store/tokenizer/
compaction/agent_types; codec -> services/autopilot_codec.py; sync compact via
ai_client.compact_messages (to_thread); AGENTKERN_DB_PATH seam. Upstreamed:
set_pinned, named sessions, list_summaries/history_ui/read_turns, db-path
override (craftwerk 45fd020, review owed). session_start asserts on agentkern
(196); LIVE TURN VERIFIED seq 232-235: dispatch -> save_turns -> role
tool_result -> render (role-string risk RETIRED). READ_FIRST.md rename (199);
start/stop.sh (200); dry-run-gate rule (201/201b); lint.sh (198).

**Context spine - Phase 2 COMPLETE as a feature (fork-era 030-190, now served
by agentkern):** segmented compaction + assembler + pre-call trigger (030-036);
eviction overlay + manifest v0 + dedup (037-042); manifest endpoint + test lane
(047-050); Context Management panel (052-053, UX 175-185); budget gauge + token
honesty + n_ctx (059-068); compact-now + visual compaction container + agent
TITLE (070-083); pin/recall/keep-from (085-093); settings server-persistence
(095-101); manifest hygiene fix - the 43k whale (124); ephemeral sweep + token
columns + get_context_status (125-134); size cap + hard_context_floor VRAM
guard (136-146); history_ui chat source + bubble kebab + evicted design
(147-174); dup-cleanup + backfill (186-190). CAVEAT: sweeps/size-cap/keep-from
were fork code, PURGED 192 - agentkern's twins (582/583/601) exist but are NOT
wired into rldeck's loop -> 194.

**Autopilot product:** SSE tool loop (max 10 rounds), 28 tools behind one gate,
confirmation gates, guardrails-as-config, schema validation, spine sessions,
resume-on-boot, restore-on-refresh incl. tool frames.

**Pipelines + infra:** LLMPresetGenerator (standalone; wire at Phase 6);
BaseLLMAdapter/LlamaCppAdapter/LLMConnector; training stack (off/on-policy,
MARL, Rust vec_env, curriculum, adaptive reward, metrics/output/checkpoints);
findings substrate (conflict_evaluator + summaries + metrics_raw);
MetadataManager; frontend tabs; Rust engine tested; ruff+black+pre-commit.

---

## 5. SCHEMA REFERENCE

**data/db/metadata.db:** presets(name PK, ...); training_runs(run_id PK,
output_path, preset_name, timestamps, max_score, avg_score_final,
termination_reason, total_env_steps, termination_counts_json, parent_run_id,
conflicts_json[confirm on disk]).
FUTURE (Phase 3): run_feature(run_id, key, value_num, value_text, kind,
analysis_version) + run_features_wide view + run_group.

**data/db/autopilot_store.db (agentkern schema v31):** seq_counter, events(seq
UNIQUE, stream, type, session_id), sessions, chat_turns(role, content, thinking,
tool_calls_json, details, status, pinned, token_count, in_context, evict_stub,
path), summaries, kb_notes, snapshots, pending_diffs, pending_tasks, documents,
skill_spans, fs_commits(inert), FTS5. Active: events/chat_turns/sessions/
seq_counter/summaries. Dormant by phase: kb_notes+FTS5 (5), pending_* (6),
skill_spans (4), snapshots (ladder port).

Run artifacts per output/<run_id>/: summary_final.json, summary_interim.json,
metrics_raw.jsonl, run_config_resolved.json, checkpoints/, video/.
FUTURE (Phase 3): analysis/summary.json + details/*.

---

## 6. ENGINEERING LESSONS (pointer + scars)

Distilled in concepts/engineering-lessons.md (owed); enforced in READ_FIRST.
Scars: gitignore-first before git rm; no trailing line-continuations; find
-prune vs -delete; safe.directory on moved trees; every mutation echoes a
countable fact; poll health before curling a restarted server; heredocs not
artifacts; assembled-view-lies applies to frontend; track promised-undelivered
explicitly; false-X on same-named files (filter by resolved import target);
insert-inside-docstring passes static checks (invoke-assert the value);
interactive pause() eats heredoc stdin (run ritual in a real terminal);
a standalone DB probe must export AGENTKERN_DB_PATH + activate rldeck_gpu
(default resolver hits the wrong store).

---

## 7. INVARIANTS - must not regress

- One gate (0.3); cheap verify (0.6); run = unit of truth (0.1); append-only
  scope (0.2); standing context scarce (0.7); findings cite evidence (0.5);
  propose-not-enact (0.4).
- Tri-language green; seed determinism; SSE/WS = projection.
- Analysis one service two clients; tool schema single source (post 195).
- -e coupling discipline (s1): consumer grep BOTH trees on shared shapes.
- Store roles: 'tool' ONLY at the LLM edge (convert_to_llm); 'tool_result' in
  the store (verified 232-235).

---

## 8. BUILD ORDER - THE FRONTIER

*Each patch anchor-validated, two-paste dry-run gate, COMMIT between batches.*

### Phase 2 - Finish agentkern adoption (FRONTIER - overdue)
- **194 hygiene service:** sweeps OFF since 192 (whale exposure - every agent
  session accretes; seq 234 already standing). DESIGN RISK: sweeps are
  self.-bound AgentLoop methods (ai_client 529-612); rldeck bypasses AgentLoop.
  Target = ContextHygiene(session_id, policy) IN AGENTKERN: sweep_ephemeral/
  cap_oversized/cleanup_dups loop-independent; AgentLoop calls it internally;
  rldeck SSE loop + harness call it directly; hygiene_report event on the bus
  (what/why/tokens) -> Context panel shows metabolism live. EPHEMERAL set
  extended with rldeck run tools (get_run_summary/get_run_details/
  compare_training_runs). Probe ai_client BEFORE patching (wrong shape =
  re-fork). Cross-repo: the service lands craftwerk-side. (sota-methods s5.)
- **195 registry adoption:** ToolRegistry + to_schema() -> delete TOOL_SCHEMAS
  + llm_tool_generator.py (single source); guardrail enforcement INTO the gate;
  update_system_prompt -> propose-staging verify (0.4 hole closes); per-tool
  listing + tool store ride this.
- **Contract seam (next craftwerk crossing, WITH terminal.py:259 fix +
  45fd020 upstream review):** agentkern/contract/ golden fixtures (session
  rows, manifest, history_ui, tool-result shapes) run by BOTH hosts + 762
  replay baselines. Outranks feature ports. Then TWIN-HOST REPLAY CI
  (sota-methods s6): both hosts' real sessions replayed on agentkern commits.
- **H4 step 5:** rldeck sessions in the harness (cross-host replay).
- Ladder ports AFTER the seam: L2 rollup, L3 delete + carve-out, drop/hide,
  snapshots, staleness, secret redaction, KB memory (sota-methods s4).

### Phase 3 - EI: data + analysis (read-only, safe; can interleave with 2-tail)
- run_feature table + RunConfig flattening + run_group (seeds).
- Versioned analysis pipeline at run-end -> analysis/summary.json + details/*.
- AnalysisService (pure callables) + routers/analysis.py + same calls as agent
  tools; Analysis panel; Studio "show impact" link.
- Cross-run battery (regression/ablation/correlation/parallel-coords/
  importance) gated on cheap signals (O(N^2) guard); multi-seed variance guard.
- TabFM config ranker spike (docs/methods/tabfm_config_ranker.md; contract:
  seed-as-column, log failures, 30-80 rows useful / 150+ solid); permutation
  importance -> SHAP as N grows. (sota-methods s1.)

### Phase 4 - Security completion (post-195 residue)
- sandbox_policy jail (presets/ + workspace/); deny-list; secret redaction at
  the boundary; append-only agent_actions log; skills port (governed spans) +
  skill store.

### Phase 5 - EI: knowledge + reaction (ACT gated by Phase 4)
- KB: findings bound to run_id + provenance + confidence; failure clustering;
  FTS5 retrieval v1; RAG loop over kb_notes at watchdog-fire ("have I seen
  this failure?") - vectors over TEXT only.
- Watchdogs: tier-1 = CHANGE-POINT DETECTION (CUSUM online; Bayesian CPD
  tier-2) in the metrics path -> proactive seam :152 -> tier-2 agent (bounded
  window, finding, evict). Learning-curve extrapolation for honest early-stop.
  ALERT default; ACT gated + cooldown. (sota-methods s2.)

### Phase 6 - EI: human-loop + active experimentation (the ceiling)
- Approvals queue (pending_diffs); deferred notes (pending_tasks); session
  binding (bound_run_id/preset - default context, not a wall); hypothesis
  register -> LLMPresetGenerator wired -> gated launch -> analyze -> KB.

### Phase 7 - Rulesets (research engine: adapt to untrained rules)
RULE_REGISTRY candidates: obstacles, superfood, poison, decaying food, portals,
shrinking arena, fog-of-war, energy, MARL food-stealing.

### Phase 8 - Training/RL features
New algorithms; curriculum; live reward shaping; finetuning UX; hyperparameter
search = ASHA/Hyperband (early-kill, watchdog-actuated) + PBT (mid-run HP
evolution over :61115) + BO warm-started by the TabFM ranker. (sota-methods s1.)

### Phase 9 - New gamemodes (design-lock per game)
Tron, Pacman, CartPole (non-grid: new obs/action/perception).

### Verify-first (re-confirm if touched)
pytest collects; cargo check advisory; agent loop dispatches; guardrails gate;
seed reproduces; spine persists + resumes; panel == agent results; roles clean
('tool' only at edge).

---

## 9. LOOSE ENDS (live debt only - V2's shipped blocks pruned; see frozen V2)

**Frontier-adjacent:**
- 194/195 + contract seam + ladder (s8 Phase 2).
- TITLE prompt (081) + async injected summarizer: upstream vs accept-loss.
- agentkern upstreams 45fd020 lack harness coverage (review at crossing).
- craftwerk-side owed: terminal.py:259 env bug; lint.sh commit; docs/ backup
  decision (blocks single-source concepts + V12 rewrite); upstream renumbering.
- crowd-eye .craftwerk sweep -> THEN delete agentkern legacy fallback
  (config.py:252, scanner.py:22). ~/.config/dev_center rm after.
- rldeck dev-center legacy retire: .dev_center/ (640K gitignored),
  data/user_config/dev_center/, docs/dev_center_ref/ (keep
  AGENT_PIPELINE_REF.md as map or archive) - own small session.
- sub_agent serialize, qtflex 047 set, publish-after-H4 (craftwerk).

**Carried bugs (confirm on disk):**
- interactive_trainer.py syntax error (black cannot parse 90:4).
- PyO3 0.21 vs py3.14 (cargo advisory; prebuilt .so loads).
- training_runs.conflicts_json missing from CREATE TABLE.
- Guardrails partly inert (max_tool_rounds hardcoded) -> 195.
- MetadataManager() re-instantiated per tool call -> hold one (195).

**Carried polish/debt:**
- keep-from advisory under budget; keep_recent in server-exact space;
  count_message JSON undercount (~45%) - estimate path only.
- recall inline-preview; draggable column resize; ContextPanel list-key +
  WorkshopTab setState warnings.
- start.sh/stop.sh hardcode sweep leftovers: start_dev*.sh /mount paths,
  readme.md outdated, in-source conflict markers, metadata.db.backup_* sweep.
- Server-panel: serverState wedge on failed start; orphan lockout polish;
  /server/logs destructive-read note.
- usePersistentState hook-merge guard; cm_sec_* direct localStorage; nested
  settings groups unused; rldeck_ap_sound dup.
- tsc --noEmit baseline ~56 errors; clean opportunistically.

**Owed decisions (resolve at implementation):** run_feature EAV vs wide;
watchdog signal set/thresholds/cooldown; when a watchdog may ACT without
per-event confirmation; session-binding default granularity.

---

## 10. USER INBOX (pointer)

docs/USER_TODO.md - read every session; agent acts + reports in the baton,
never edits; human removes. Phase 6 adds the in-app deferred-notes sibling.

---

## 11. RECONCILE-FIRST GREP BLOCK (what session_start.sh asserts)

- git repo; ONE baton; doc layout (ROADMAP_V3.md, READ_FIRST.md, concepts/
  incl. sota-methods.md, legacy/ incl. frozen V1+V2).
- pytest collects; agent layer imports TF-FREE.
- agentkern asserts (196): agentkern.agent_types dataclasses;
  services.autopilot_codec convert_to_llm/from_llm_dict; agentkern.store_db
  connect/db_path; agentkern.session_store save/load/rename/list;
  agentkern.store_compaction load_active_context/history_ui.
- spine: autopilot_store.db events/chat_turns/sessions; manager resumes.
- endpoints: /history, /session{,save,load} spine-backed.
- one gate: exactly one execute_tool; (post 195) one schema source.
- NEGATIVE: no run_feature, no analysis/, no watchdog, no agent_actions, no
  tool/skill store, update_system_prompt still model-callable (until 195);
  kb_notes/pending_* dormant.
- cargo check advisory only.
"""

def main():
    if not V2.exists():
        print("\u274c ABORT: V2 missing"); sys.exit(1)
    if V3.exists() or FROZEN.exists():
        print("\u274c ABORT: V3 or frozen V2 already exists"); sys.exit(1)
    lines = len(BODY.splitlines())
    print(f"V2: {len(V2.read_text().splitlines())} lines -> V3: {lines} lines")
    if DRY:
        print("\U0001f50d DRY RUN OK - will freeze V2 -> legacy, write V3"); return
    shutil.copy2(V2, FROZEN)
    V3.write_text(BODY)
    V2.unlink()
    print("\u2705 APPLIED patches/205: V2 frozen verbatim, ROADMAP_V3.md written")

if __name__ == "__main__":
    main()
