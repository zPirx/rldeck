#!/usr/bin/env python3
"""203: docs/concepts/sota-methods.md - the deep model behind roadmap 202 lines."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "docs/concepts/sota-methods.md"
DRY = "--dry-run" in sys.argv

BODY = """<!-- Deep model for the roadmap-202 banked lines. Cite as `sota sN`.
     Source: session 2026-07-05 (agentkern hardening) + prior chats
     (TabFM Jul-04, EI Jun-14, parity Jun-24). Staleness: bump at Phase 3/5/8. -->

# SOTA Methods - the deep model (rldeck)

## s1 CONFIG SEARCH (Phase 8)
- ASHA/Hyperband: successive halving - launch many, kill the bottom
  fraction at budget rungs. THE direct GPU-hour saver; composes with the
  watchdog tier (a kill signal IS a watchdog action, Phase-4 gated).
- PBT: population evolves HPs MID-RUN (exploit+explore). Fits rldeck
  uniquely: live-retune over IPC :61115 + adaptive_reward_manager are the
  actuation seam already on disk.
- Bayesian opt (GP surrogate): principled next-config. COMPOSITION: TabFM
  ranker (zero-shot over runs.csv) warm-starts BO's prior; BO takes over
  as N grows. TabFM data contract (from Jul-04 session): one row per run,
  features = varied knobs ONLY + seed AS A COLUMN (model sees noise),
  target = final_eval_score or converged 0/1; log EVERY run incl. crashes
  (dropping failures biases optimistic); ~30-80 rows = beats-next-guess,
  150+ = solid. Permutation importance over the SAME log answers "which
  knob matters" free; SHAP upgrades it when N grows.

## s2 RUN ANALYSIS (Phase 5 watchdogs)
- Change-point detection = the watchdog backbone: CUSUM (cheap, online,
  tier-1 in the metrics path) or Bayesian online CPD (probabilistic,
  tier-2). Detects collapse/plateau/regime-shift in episodes, not
  interim-summary lag. Replaces hand-rolled slope thresholds.
- Learning-curve extrapolation (parametric fit / freeze-thaw BO): predict
  final score from a partial curve -> honest early-stop, the answer to
  "short runs lie" (rejected truncated-run proxies, Jul-04).
- Off-policy evaluation: estimate a policy's value from logged data
  without a full run - relevant once checkpoints + replay data accumulate.

## s3 THE THREE-LAYER SPLIT (never conflate - EI s4 sharpened)
- NUMBERS -> statistics (regression/ablation/correlation/importance over
  run_feature). Never embeddings; cosine cannot answer sensitivity.
- TEXT (findings/notes/rationales) -> vector index + RAG LOOP: retrieval
  is the missing half (index idea exists; the agent asking "have I seen
  this failure?" at watchdog-fire time is the loop).
- PROVENANCE -> relational lineage graph (run->parent_run, preset->derived,
  finding->run). Exact, symbolic, never embedded.

## s4 CONTEXT LADDER (agentkern H3, AFTER the contract seam)
rldeck lacks (Jun-24 parity): L2 rollup (recursive summarization done
right), L3 delete + carve-out, drop/hide family, snapshots, staleness
scoring, secret redaction, KB long-term memory. Port order: contract seam
FIRST (shape safety), then ladder rungs each as own patch.

## s5 HYGIENE-AS-SERVICE (the 194 design)
RISK: sweeps are self.-bound AgentLoop methods (ai_client 529-612);
rldeck bypasses AgentLoop (re-entrant SSE loop, extraction s4). Wrong
call shape re-forks the unified core.
DESIGN: ContextHygiene(session_id, policy) in agentkern - sweep_ephemeral/
cap_oversized/cleanup_dups as loop-INDEPENDENT methods; AgentLoop calls it
internally; rldeck SSE loop + harness call it directly; emits
hygiene_report on the event bus (what evicted, why, tokens reclaimed) ->
Context panel shows metabolism LIVE. rldeck 194 = first consumer.
EXPOSURE: sweeps OFF since 192 - every rldeck agent session accretes
unswept whales (the 43k class). 194 is overdue.

## s6 TWIN-HOST REPLAY CI (product direction)
Every real rldeck AND craftwerk session = a free regression scenario
(append-only spine). On agentkern commits: replay both hosts' histories
against the changed core, diff trace shape (762 baselines + H5 harness).
Behavioral compatibility proven against REAL usage - the -e coupling
liability becomes the shippable USP. Pairs with the contract seam
(goldens = shape contract, replay = behavior contract).
"""

def main():
    if F.exists():
        print("\u274c ABORT: file exists"); sys.exit(1)
    if DRY:
        print(f"\U0001f50d DRY RUN OK - will write {F.relative_to(ROOT)} ({len(BODY.splitlines())} lines)"); return
    F.write_text(BODY)
    print(f"\u2705 APPLIED patches/203 -> {F.relative_to(ROOT)}")

if __name__ == "__main__":
    main()
