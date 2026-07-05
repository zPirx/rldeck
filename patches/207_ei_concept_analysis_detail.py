#!/usr/bin/env python3
"""207: experiment-intelligence.md - full analysis-methods detail (rldeck-only
depth): single-run battery, cross-run, TabFM contract, watchdog math, triggers."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "docs/concepts/experiment-intelligence.md"
BAK = ROOT / "docs/.bak/experiment-intelligence.md.pre207.bak"
DRY = "--dry-run" in sys.argv

ADD = """

## Addendum A - Analysis methods in DETAIL (2026-07-05; supersedes thinner
## treatments; sota-methods.md s1-s3 is the index, THIS is the depth)

### A1 Single-run battery (run at EVERY run-end, success or fail - cheap vs training)
- Downsampling: reuse the Ep/pt binning; store downsampled curves in
  analysis/details/ so the panel never re-reads metrics_raw.jsonl.
- Summary stats: final/max/mean+-std score, episodes-to-threshold, slope of
  last-k window, reward composition breakdown.
- Learning-dynamics extraction: phase boundaries (warmup/climb/plateau),
  time-to-first-food-class events, epsilon-vs-score correlation.
- Failure classification: termination_reason + curve signature -> failure
  class (collapse / never-learned / oscillation / early-stop / crash).
  Classes feed the Phase-5 failure-cluster KB.
- Versioned: analysis/summary.json carries analysis_version; raw preserved ->
  improving an analyzer re-runs history retroactively ("never skimp on
  analysis" compounds).

### A2 Cross-run battery (the fleet view - gated, O(N^2) guard)
- Regression/sensitivity: param -> outcome holding others ~constant, over
  run_feature. Multi-seed runs collapse to mean+-std via run_group FIRST;
  refuse confounded comparisons (variance guard).
- Ablation: runs differing in ONE param; parallel-coordinates + correlation
  matrix as panel views.
- Feature importance: permutation importance FIRST (free, reuses the log,
  honest at small N); SHAP when N grows (per-run attribution, interactions).
  NOT truncated-run proxies - late convergence makes short runs lie.
- Gates: new-best score | sweep complete | failure-cluster match. On fire:
  full battery -> ONE canonical cross-run summary; the agent reads the
  summary, never the raw matrix.

### A3 TabFM config ranker (the zero-shot surrogate; methods doc:
### docs/methods/tabfm_config_ranker.md)
- Contract: one row per FINISHED run (incl. crashes - dropping failures
  biases optimistic). features = knobs actually varied + seed AS COLUMN
  (model sees noise); target = final_eval_score (reg) or converged (clf).
  Fixed knobs omitted.
- Utility curve: ~30-80 rows beats next-guess; 150+ solid. Leave-one-out
  spearman = the self-check before trusting ranks.
- Composition: TabFM ranks candidates cheaply -> warm-starts BO's prior ->
  BO takes over as N grows; ASHA kills the launched losers early; PBT
  evolves survivors mid-run over :61115. Four methods, one funnel.

### A4 Watchdog math (Phase 5 tier-1; formal, not hand-rolled slopes)
- CUSUM online change-point: cumulative deviation from a rolling baseline;
  fires on drift AND collapse; O(1) per episode - lives IN the metrics path.
- Bayesian online CPD as tier-2 (run-length posterior) when CUSUM fires
  ambiguously.
- Learning-curve extrapolation (parametric fit: power-law/exponential
  family, or freeze-thaw BO): predicted-final +- CI -> honest early-stop
  proposals (gated, 0.4).
- Tuning owed at implementation: signal set, thresholds, cooldown (s9).

### A5 The three-layer split (NEVER conflate)
- run_feature numbers -> statistics (A1/A2). Embeddings cannot answer
  sensitivity.
- kb_notes text -> FTS5 v1, vectors LATER, plus the RAG LOOP: at
  watchdog-fire the agent queries "seen this failure signature?" before
  reasoning fresh.
- Provenance -> relational lineage (run->parent, preset->derived,
  finding->run). Exact, symbolic, never embedded.
"""

def main():
    src = F.read_text()
    if "Addendum A - Analysis methods in DETAIL" in src:
        print("\u274c ABORT: addendum already present"); sys.exit(1)
    if DRY:
        print(f"\U0001f50d DRY RUN OK - will append {len(ADD.splitlines())} lines"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, BAK)
    F.write_text(src.rstrip() + ADD)
    print("\u2705 APPLIED patches/207 -> experiment-intelligence.md (+Addendum A)")

if __name__ == "__main__":
    main()
