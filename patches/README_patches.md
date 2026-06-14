# rldeck - patch log

Greppable record of every numbered patch. Line-initial uppercase-colon tags
(`grep "^ROOT:"` / `^GOTCHA:` / `^LESSON:`). Newest batch on top. Format: READ_FIRST s11.

## 2026-06-13 - patches 006..007 (autopilot token counter - dev-center context port, step 1)

### 006 - real token counter (tokenizer port) replaces chars//4
ROOT:   estimate_tokens summed only message content//4 - ignored tool_calls + the chat template; no real tokenizer.
FIX:    copied dev-center tokenizer.py into apps/rldeck/api/services/autopilot/context/; count_message made tolerant of OpenAI-dict messages; estimate_tokens counts via the tokenizer (Qwen3 vocab/calibrated), never-raises chars//4 fallback.
ANCHOR: role = getattr(m, "role", "") ; the estimate_tokens chars//4 body.
SMOKE:  count_text + dict-assistant count_message + AutopilotManager(None).estimate_tokens() headless, all >0.
LESSON: a new file copied from a frozen reference is a cp + in-place edit, not an artifact rewrite - reuse the on-disk source.

### 007 - server-exact prompt_tokens (include_usage)
ROOT:   the llama.cpp adapter never requested/parsed usage, so the true prompt size (system + TOOL SCHEMAS + template) was invisible; the estimate undercounts ~3x.
FIX:    adapter sends stream_options.include_usage + yields the trailing usage chunk; the SSE loop hands prompt_tokens to manager.record_prompt_tokens; estimate_tokens prefers server-exact, resets on clear/load.
ANCHOR: "stream": True, ; yield delta ; the finish_reason block ; the estimate_tokens return block.
SMOKE:  headless record_prompt_tokens flips source to server_exact then clear resets to estimate; live /context after a turn shows source server_exact.
GOTCHA: a backgrounded restart races an immediate curl - empty body makes json.tool throw "Expecting value"; poll /api/train/status first.
LESSON: server-exact shows the real per-turn floor is ~3.5k tok (estimate said ~1.2k) - 21 tool schemas + system prompt, invisible to the estimate. Compaction threshold (port patch 3) budgets off server-exact.

### NOT done (deliberate)
- agent_types + the spine (port patch 2) -> own session, ROADMAP s8 Phase 0/4.
- stream_options guard for older llama.cpp builds -> only if one ever 400s (verified on qwen3.6-27B).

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

## 2026-06-14 - patches 008..012 + metrics uPlot migration (smooth metrics charts)

### 008 - recharts ResponsiveContainer debounce
ROOT:   resize fired a full recharts SVG re-measure/redraw every frame (FIX-ASAP).
FIX:    debounce={100} on both ResponsiveContainers (commit redraw on settle).
ANCHOR: <ResponsiveContainer width="100%" height="100%">
SMOKE:  drag the right handle - chart holds during drag, redraws on release.
LESSON: ResponsiveContainer debounces its own ResizeObserver - one prop covers all resize sources.
NOTE:   superseded - MetricsPanel later migrated off recharts entirely.

### 010 - READ_FIRST live-frontend / hot-reload workflow
ROOT:   confusing install handoffs; server start/stop left implicit.
FIX:    +s2.2 (server stays up; Vite HMR / uvicorn reload; restart only on new dep / entrypoint); s1 heredoc-over-artifact for rewrites; s14 scar.
ANCHOR: "the running server IS the seam." / "= an inline ARTIFACT; the human saves it."
SMOKE:  grep "2.2 LIVE FRONTEND" docs/READ_FIRST_CLAUDE.md

### metrics: recharts -> uPlot (canvas) migration  [cat-rewrites, .bak chain in docs/.bak/]
ROOT:   SVG-DOM reconcile of 10k-14k pts x N series can't resize/redraw at 60fps; point-cap rejected (lossy), spline rejected (overshoot).
FIX:    MetricsPanel on uPlot canvas (combined + grid). Flexbox-safe: uPlot mounts ABSOLUTE inset:0, observe a separate host -> no infinite-resize loop. Legend off + custom setCursor tooltip (raw values, edge-flip). x pinned flush. Per-series y-domain from FULL-RES data (Ep/pt smooths line, never moves axis). Ep/pt as a wheel-able select. recharts dropped from this file.
SMOKE:  14k run, Combined + Grid - live-smooth resize, crisp, hover; Ep/pt does NOT rescale axes.
GOTCHA: uPlot in flex grows to infinity if sized off the element its ResizeObserver watches - mount absolute, observe host.
GOTCHA: uPlot draws straight segments; recharts used type="monotone" (smoothed) - raw spiky data looks "doubled" (up+down strokes), not a bug.
LESSON: stop guess-patching a chart - probe the data (the "axis vs highscore" mismatch was a different score field, not the chart).

### 012 - ROADMAP checkout amend
FIX:    FIX-ASAP moved s8 Phase 1 -> s4 baseline; s9 += KPI-panel UX + uplot dep/011/bak debt.

### NOT done (deliberate)
- 009 point cap (REVERTED) -> user keeps full data + Ep/pt control. logged ROADMAP s9.
- 011 uPlot spline -> optional, NOT adopted (lines linear). patch file kept.
- [UX] KPI panel tracks last-finished run, not gallery selection -> ROADMAP s9 (user to rethink).
