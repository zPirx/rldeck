# rldeck - patch log

Greppable record of every numbered patch. Line-initial uppercase-colon tags
(`grep "^ROOT:"` / `^GOTCHA:` / `^LESSON:`). Newest batch on top. Format: READ_FIRST s11.

## 2026-06-13 - patches 001..003 (workflow scaffold: roadmap seeding)

### 001 - roadmap: log graph-panel resize-stutter fix (FIX-ASAP)
ROOT:   user report - the metrics graph fully redraws on every resize/scale movement.
FIX:    anchored bullet under ROADMAP s8 Phase 1 with technique direction (throttle
        resize via ResizeObserver+rAF, memoize series, commit redraw on resize-END).
ANCHOR: "### Phase 1 - Stabilize / refactor / tests / cleanup"
SMOKE:  grep -c '\[FIX-ASAP\]' docs/ROADMAP_V1.md == 1
LESSON: roadmap edits are anchored merge-patches, dry-run first (READ_FIRST s10.1).

### 002 - roadmap s9: log PyO3/py3.14, interactive_trainer syntax error, ruff-missing
ROOT:   recon surfaced 3 live-debt items absent from the V1 cut.
FIX:    3 bullets prepended to ROADMAP s9 loose-ends.
ANCHOR: "- `build/` orphan dev-center files still on disk"
SMOKE:  grep interactive_trainer.py docs/ROADMAP_V1.md
GOTCHA: black "Cannot parse: 90:4" -> src/training/interactive_trainer.py cannot
        import; PyO3 0.21 caps at py3.12 so the rust engine cannot rebuild on py3.14.

### 003 - roadmap s9: correct the stale ruff bullet + scope session_start ruff
ROOT:   002's "ruff not installed" went stale within the session (ruff 0.15.17 got
        installed); full-tree `ruff check .` stalls.
FIX:    replaced the bullet with the real baseline (1502 errors / 456 auto-fixable,
        scoped to `src apps`); trivial inline sed scoped session_start.sh ruff to `src apps`.
ANCHOR: "- **ruff not installed in `rldeck_gpu`**"
SMOKE:  grep 'Lint baseline: ruff 0.15.17' docs/ROADMAP_V1.md ; grep -c 'ruff check src apps' session_start.sh == 1
LESSON: a freshly-added roadmap claim can go stale in the SAME session - re-verify
        env facts before trusting them.

### NOT done (deliberate)
- interactive_trainer.py:90 syntax fix -> ROADMAP s9 (offered as patch 004, Phase 1).
- ruff `[tool.ruff.lint]` config migration + the 456 auto-fixes -> Phase 1.
