#!/usr/bin/env python3
"""202: ROADMAP_V2 - bank SOTA analysis/context methods + 194 design risk +
hygiene-service + twin-host replay CI (session 2026-07-05 insights)."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "docs/ROADMAP_V2.md"
BAK = ROOT / "docs/.bak/ROADMAP_V2.md.pre202.bak"
DRY = "--dry-run" in sys.argv

A = "**Settled (session 196+, cross-repo direction):**"
INS = """**Banked (session 196-201b, SOTA + design insights - source for Phases 3/5/8):**
- SOTA config-search candidates (Phase 8 hyperparam search): ASHA/Hyperband
  (early-kill bad runs - the direct GPU-hour saver), Population-Based Training
  (mid-run HP evolution; fits the :61115 live-retune + adaptive_reward seam),
  Bayesian opt w/ GP surrogate (composes with the TabFM ranker: TabFM warm-starts
  BO), SHAP over the run-features table (rigorous vs permutation importance).
- SOTA run-analysis (Phase 5 watchdogs): change-point detection (CUSUM /
  Bayesian online CPD) = the formal backbone for plateau/collapse watchdogs,
  not hand-rolled slopes; learning-curve extrapolation (parametric fit /
  freeze-thaw) = the honest short-run answer; off-policy evaluation noted.
- Context-SOTA (agentkern H3 continuation, AFTER contract seam): L2 rollup +
  L3 delete ladder + staleness + snapshots + secret redaction are the rungs
  rldeck lacks (Jun-24 parity check); RAG loop over kb_notes (vector index
  exists as idea, retrieval loop does not); recursive summarization = L2/L3
  done right.
- 194 DESIGN RISK (unverified): sweeps are self.-bound AgentLoop methods
  (ai_client.py:529-612); rldeck bypasses AgentLoop. Options: thin AgentLoop
  instance as service vs lift sweeps to loop-independent functions. Wrong
  shape = re-fork. Probe ai_client before patching.
- HYGIENE-AS-SERVICE (proposed agentkern feature): ContextHygiene(session_id,
  policy) - sweep/cap/dedup loop-independent; AgentLoop + rldeck SSE loop +
  harness all consumers; hygiene_report event on the bus (evicted what/why/
  tokens) -> Context panel shows metabolism live. 194 = first consumer.
- TWIN-HOST REPLAY CI (product direction): every real rldeck AND craftwerk
  session replayed against the shared core on agentkern commits (762 replay +
  H5 harness + append-only spine = free recordings). Behavioral compat
  verified against real usage - the coupling liability becomes the USP.
- WHALE EXPOSURE NOTE: sweeps OFF since 192 means every rldeck agent session
  accretes unswept tool results (seq 234 find_training_runs already standing).
  194 is overdue, not optional.

**Settled (session 196+, cross-repo direction):**"""

def main():
    src = F.read_text()
    n = src.count(A)
    print(f"anchor x{n}")
    if n != 1:
        print("\u274c ABORT (nothing written): anchor count != 1"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, BAK)
    F.write_text(src.replace(A, INS, 1))
    print("\u2705 APPLIED patches/202 -> ROADMAP_V2.md s9 (+32 lines)")

if __name__ == "__main__":
    main()
