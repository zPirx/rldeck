# rldeck - patch log

Greppable record of every numbered patch. Line-initial uppercase-colon tags
(`grep "^ROOT:"` / `^GOTCHA:` / `^LESSON:`). Newest batch on top. Format: READ_FIRST s11.

## 2026-06-13 - patches 004..005 (session_start polish + dev-center transfer source)

### 004 - session_start.sh: expand KEY FILES to the real spine + fix ruff summary
ROOT:   KEY FILES listed only the 5 import-assert files; the census missed the
        training/rust/frontend/backend spine. ruff line tail-1'd the wrong summary.
FIX:    appended ~18 spine files to the KEY FILES loop (single-line anchor append);
        ruff line greps 'Found N' now.
ANCHOR: "  apps/rldeck/api/routers/autopilot.py ; do"
SMOKE:  ./session_start.sh -> 28 KEY FILES all OK; ruff shows 'Found 1502 errors'.
LESSON: KEY FILES = a load-bearing-file census (existence + line count), SEPARATE
        from the import-asserts; it grows with the project.

### 005 - roadmap Phase 0: pin the dev-center transfer SOURCE path + grep targets
ROOT:   next session loses the pasted dev-center artifacts; the live repo is on disk
        and must be named in the roadmap to survive context loss.
FIX:    TRANSFER SOURCE block added to ROADMAP s8 Phase 0 (/home/dave/Progs/dev-center
        + priority ports + the docs/dev_center_ref/ target).
ANCHOR: "audit), each adapted to rldeck, not copied:"
SMOKE:  grep -c 'home/dave/Progs/dev-center' docs/ROADMAP_V1.md == 1
LESSON: knowledge living only in a chat context must be pinned to an on-disk path in
        the roadmap before checkout, or it's lost.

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
