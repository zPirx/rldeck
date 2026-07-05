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


## 2026-06-14 - patches 022-029 (autopilot spine -> durable sessions, restore, UI)

### 022 - GET /api/autopilot/history
ROOT:   panel held chat in React state only, no history endpoint -> lost on refresh.
FIX:    added GET /api/autopilot/history -> get_manager().get_history().
ANCHOR: @router.get("/context")
SMOKE:  curl /api/autopilot/history returns the conversation.

### 023 - restore chat on mount (SUPERSEDED by 029)
ROOT:   panel never fetched history on mount.
FIX:    mount useEffect fetches /history -> Message[] (text only).
ANCHOR: useEffect(() => { loadSessionList(); }, [loadSessionList]);
GOTCHA: text-only; tool frames not rebuilt -> fixed in 029.

### 024 - Option 1: spine-backed save/load
ROOT:   two parallel session systems (JSON blob vs spine).
FIX:    history.rename_session (re-key events); manager.save_current_session_as;
        /session{,/save,/load} -> spine; old JSON methods export-only.
ANCHOR: def list_sessions(): / save_session call / load_session call.
SMOKE:  headless: append -> save_current_session_as('exp-A') -> list_sessions()==['exp-A'].
LESSON: unify duplicate persistence at the ROUTE edge to avoid touching unknown bodies.

### 025 - settings persistence + Reset
ROOT:   inferenceOpts (incl input_rows) in React state only -> reset on reload.
FIX:    localStorage init + persist effect (mirrors soundSettings); DEFAULT_INFERENCE
        + Reset button in the settings header.
ANCHOR: function AutopilotPanelBase / inferenceOpts useState / sound persist effect /
        ap-inference-header block.

### 026 - autopilot always-on
ROOT:   the enable/disable toggle was unneeded.
FIX:    enabled default true; removed the toggle button.
ANCHOR: const [enabled, setEnabled] = useState(false); / the toggle button block.
GOTCHA: handleToggleEnabled now dead (ROADMAP s9 debt).

### 027 - borderless bubbles + settings unfold upward
ROOT:   white frames on bubbles; settings header drifted up on open.
FIX:    removed .ap-msg-bubble border + --user border-color; .ap-inference-panel
        column-reverse so the header pins to the bottom.
ANCHOR: bubble border line / --user background line / .ap-inference-panel rule.

### 028 - SUPERSEDED (reverted, file swept)
ROOT:   misdiagnosed the expand "pop" as needing autoscroll removal.
FIX:    none (reverted) -> 029.
LESSON: a UI bug that fails once means the assembled view lied - read the render path
        + CSS before re-patching (probe-first applies to frontend).

### 029 - restore tool frames + expand-into-view + scoped autoscroll
ROOT:   restore dropped tool frames; autoscroll fired on every messages change (the
        real cause of the expand "pop"); removing it hid expanded content.
FIX:    mount restore rebuilds ToolCallFrame from stored tool_calls + tool_result;
        MessageBubble scrolls a frame into view (block:nearest) on expand; autoscroll
        deps -> [messages.length, lastMsgLen, streaming].
ANCHOR: the 023 mount block / the [messages] autoscroll effect / MessageBubble open /
        the ap-msg--tool div.
SMOKE:  DB roles {assistant:14, tool_result:4, user:11}; refresh shows frames; expand
        scrolls in place; new message scrolls to bottom.
LESSON: global autoscroll for new/streaming, per-element scroll for in-place reveals.

### NOT done (deliberate)
- session_start.sh V1->V2 ref-sweep -> owed (needs the script source).
- context-spine completion (compaction/eviction) -> ROADMAP V2 Phase 2 (frontier).

## 2026-06-14 - patches 030-036 (Phase 2: context compaction spine + autopilot UI)

### 030 - compaction pure-module port
ROOT:   Phase 2 frontier needed the compaction spine; dev-center source present but AUTOPILOT_PORT_PLAN.md absent on disk.
FIX:    ported compaction.py (find_cut_point/estimate_tokens/serialize_conversation) -> autopilot/context/compaction.py; store_compaction subset (load_active_context/save_compaction_summary/_summary_message_from_row, active_restore_ceiling stubbed) -> autopilot/store/store_compaction.py. Imports rewired to rldeck store_db + autopilot.context.tokenizer; sync summarizer + skills-token fns NOT ported.
ANCHOR: new files (cat heredoc).
SMOKE:  find_cut_point synthetic + load_active_context(default) exercises summaries/chat_turns columns + TF-free.
LESSON: the manager owns the single size number (006/007); compaction stays per-message-estimate only.

### 031a - the fold engine
FIX:    mark_out_of_context (in_context=0 writer) -> history.py; async compact_messages(injected summarizer) -> store_compaction.py (segmented: prior summaries stand, never re-summarized).
SMOKE:  synthetic over-threshold session folds 5->3, summary persisted, raw evicted, TF-free.
GOTCHA: the smoke wrote into the LIVE autopilot_store.db (cleaned in 032).

### 031b - pre-call loop wiring
FIX:    maybe_compact_history manager method (connector-backed async summarizer + load_active_context reload) + guarded call at the top of routers/autopilot.py _run_agent_loop.
ANCHOR: "if await manager.maybe_compact_history", "def record_prompt_tokens".
SMOKE:  stub-connector fold over/under threshold; dict-native reload.
GOTCHA: model hard context (n_ctx) not surfaced in the autopilot layer -> used a soft compact_threshold (24000) instead of compute_suspend_floor; hard-aware floor deferred (s9).

### 032 - cleanup smoke sessions (maintenance)
ROOT:   030/031 state-mutating smokes wrote __*smoke*__ sessions into the live db; global seq outranked 'default'; resume-most-recent loaded a SMOKE session into the live agent (the stuck "29,972" / blank token count).
FIX:    backup db + DELETE %smoke% sessions across events/chat_turns/summaries; reload default.
GOTCHA: "python patches/NN.py" puts patches/ (not repo root) on sys.path -> first version's "import apps" failed; compute the db path directly from __file__.
LESSON: state-mutating smokes must target an ISOLATED db; patch scripts importing apps/src need sys.path.insert(0, ROOT). (READ_FIRST s14)

### 033 - compaction setting + auto-enable cleanup (frontend)
FIX:    "Compact at (tok)" slider on inferenceOpts (rides /chat -> 031b); removed the inert "Auto-enable with server" switch + its effect/field/default.
ANCHOR: include_thinking/input_rows; autoEnable_setting; prevServerOnline.

### 034 - system messages (C)
FIX:    backend _sse("system") after a fold; frontend system render branch + case "system" dispatch + welcome on empty-history mount.
ANCHOR: maybe_compact_history block; "const isUser"; 'case "error"'; "if (hist.length)".

### 035 - wire AutopilotServerLog (frontend)
FIX:    new AutopilotServerLog strip polling /server/logs, mounted below ToolActivityPanel; rows/font controls added to LLMServerTab.
GOTCHA: number inputs broken + per-component delta-state (both fixed in 036).

### 036 - shared server-log + spinners + clickable headers
ROOT:   each panel held the log in local state + its own poller; unmount wiped state and the delta endpoint consumed lines once -> both panels blank on tab switch.
FIX:    module-level useServerLog hook (one buffer + one poller, survives unmount); LLMServerTab uses it (dropped its poller); dark NumSpin stepper (mousewheel + buttons); whole expanded headers clickable to collapse.
ANCHOR: usePersistentState import; logLines useState; the isRunning log effect; ServerLog onClear; ServerLog fn def; the input block; ap-activity-header.
LESSON: a controlled number input that clamps every keystroke jumps to garbage (empty->NaN->min); use a stepper.

### NOT done (deliberate)
- Phase 2 patch 4: manifest + evict/restore/drop as AGENT tools + inspector-panel backend -> ROADMAP s8 (now the frontier).
- hard-aware compute_suspend_floor (needs n_ctx surfaced) -> ROADMAP s9.
- guardrails (confirm delete/start/stop/edit) -> "pending approvals" panel + in-chat confirm dialogs (Phase 4 one-gate/registry + Phase 6 pending_diffs) -> ROADMAP s8/s9.
- enrich the compaction system message with N->M token counts -> ROADMAP s9.
- orphan "// Poll log lines when running" comment left in LLMServerTab (anchor-ASCII tradeoff) -> ROADMAP s9.

## 2026-06-16 - patches 037-038 (context eviction overlay + workflow)

### 037 - eviction overlay store module
ROOT:   Phase 2 eviction half needs the producers; load_active_context already honors in_context=2 + stub.
FIX:    new autopilot/store/store_files.py - evict_turns/restore_evicted (verbatim minus the absent memo) + evicted_stubs/evicted_turn_ids reads.
ANCHOR: new file (no anchor); ast.parse + no-clobber guard in --dry-run.
SMOKE:  isolated db copy - evict flips 1->2 + sets stub with content verbatim; restore 2->1 clears stub, bytes intact.
GOTCHA: dev-center invalidate_loaded_files_memo is absent here (loaded-files index is Phase 5) - dropped from the port.
LESSON: the baton said "unstub active_restore_ceiling" but that stub is the snapshot-restore ceiling, NOT eviction - eviction needs no ceiling; left stubbed.

### 038 - READ_FIRST recon convention
ROOT:   recon delivery convention unpinned; a /tmp scratch script broke an auto-send terminal.
FIX:    s1 bullet (recon runs as a bash-over-stdin heredoc; only patches/NN.py written to disk) + matching s14 scar.
ANCHOR: the "1.1 Single-clipboard heredoc" header + the s14 always-on-toggle scar line.
GOTCHA: first cut's anchor spanned an on-disk line wrap (65/66) -> 0 matches; re-anchored on the header (cat -A scar).

### NOT done (deliberate)
- context_manifest -> patch 5 (needs estimate_tokens). ROADMAP s8 Phase 2.
- drop_turns -> needs set_turn_status_range (unported). ROADMAP s9.
- evict/restore tool registration -> patch 5 (needs the execute_tool dispatch probe). ROADMAP s8.

## 2026-06-16 - patches 039-043 (eviction tools + manifest + panel decision)

### 039 - evict_context / restore_context tools
ROOT:   producers shipped (037) but no agent-facing way to call them.
FIX:    two _tool_ methods + schemas + dispatch entries, all through the one execute_tool gate (0.3).
ANCHOR: TOOL_SCHEMAS list head; "dispatch = {"; "_tool_get_status" (insert before).
SMOKE:  isolated db; AutopilotManager.__new__ + execute_tool drives evict 1->2 and restore 2->1 end-to-end.
LESSON: a producer without a gate entry is invisible to the agent - ship the tool in the same batch.

### 040 - context_manifest v0 store module
ROOT:   evict_context needs targets; the agent had no way to enumerate context.
FIX:    new store_cleanup.py - context_manifest(session_id) pure read (state/pinned/preview per turn).
ANCHOR: new file; ast.parse + no-clobber.
GOTCHA: drop/delete family deferred - needs set_turn_status_range, unported (s9).

### 041 - context_manifest tool
FIX:    schema + dispatch + _tool_context_manifest through the one gate.
ANCHOR: same three as 039 (unchanged lines, still 1x each).
SMOKE:  gate returns {items:[...]}; discover->evict reflects state in the manifest.

### 042 - context_manifest is_duplicate_of (dedup)
ROOT:   redundant turn bodies (repeat reads / tool results) bloat context invisibly.
FIX:    exact (length, sha1) match -> lowest-seq canonical event_id; deterministic algorithm per the dev-center spec.
ANCHOR: .bak-guarded full-module rewrite (small owned file); idempotent on "is_duplicate_of".
SMOKE:  every flagged dup points at a strictly-earlier canonical turn (7/41 in the live copy).

### 043 - ROADMAP s2: Context Management / Skills panel decision
FIX:    settled - ONE merged Context panel (background/compact, expandable manifest); Skills panel separate from RULE_REGISTRY.
ANCHOR: "- **TUI is frozen.**" (insert before); idempotent.

### NOT done (deliberate)
- drop_turns -> needs set_turn_status_range (unported). ROADMAP s9.
- manifest tokens/in_assembler -> needs the assembler's _message_from_row. ROADMAP s9 / baton 007 probe.
- Context Management React panel -> next-session frontier (baton 007).
- pin setter (manifest reports pinned; nothing flips it). ROADMAP s9.

## 2026-06-16 - patches 044-045 (checkout move + dev-center transfer)

### 044 - ROADMAP checkout move (037-042 -> baseline)
ROOT:   eviction half shipped; s8 frontier + s4 baseline + s9 debt needed reconciling.
FIX:    s4 eviction-overlay baseline bullet; Phase 2 re-marked SHIPPED 037-042; s9 new-debt block.
ANCHOR: Phase 2 header; "- SSE tool-calling loop"; "New debt (checkout 030-036)".

### 045 - ROADMAP port-plan repath + transfer pointers
ROOT:   port plan recreated at docs/ (was [MISSING]); dev-center source tree going out of reach.
FIX:    repath refs -> docs/AUTOPILOT_PORT_PLAN.md; cleared the s9 MISSING debt; grep-pointers to docs/AGENT_PIPELINE_REF.md + frozen docs/dev_center_ref/code/; pinned the session-start-docs-in-docs rule (s2).
ANCHOR: 5 anchors incl. the 2-line s9 MISSING bullet; idempotent on a sentinel.
LESSON: a misfiled doc (port plan under dev_center_ref/) cost a re-paste - session-start docs live in docs/ (now an s2 rule).

### Transfer (scan+copy, not a numbered patch)
- Froze 24 dev-center modules into docs/dev_center_ref/code/ before /home/dave/Progs/dev-center goes out of reach: gate=tool_registry.py, sandbox=sandbox_policy.py, redaction=secret_scan.py, skills=store_skills.py + patches 190..208, loop=ai_client.py, full store family.
- docs/AGENT_PIPELINE_REF.md maps ported-vs-owed + the 3-layer security model (path jail + secret redaction + mode/skill-authority).
- Removed 3 venv name-collision impostors (codec/tokenizer/skills .py).

## 2026-06-16 - patches 047-050 (manifest endpoint + autopilot test lane)

### 047 - manifest endpoint
ROOT:   panel needs per-turn context state but only /context (tokens) was exposed
FIX:    GET /api/autopilot/manifest -> manager.get_context_manifest() -> store_cleanup.context_manifest (one data path)
ANCHOR: "async def _tool_context_manifest", '@router.get("/system_prompt")'
SMOKE:  curl /api/autopilot/manifest -> items[] with state/pinned/is_duplicate_of
LESSON: reuse the tool's backend for the HTTP read - no second data path (0.3 spirit)

### 048 - spine test suite
ROOT:   no autopilot tests (Phase 1 owed); persistence/eviction invariants unverified
FIX:    isolated-store fixture (RLDECK_PROJECT_ROOT=tmp) + persistence/eviction/manifest tests (6)
ANCHOR: new files tests/conftest.py + tests/test_autopilot_spine.py
SMOKE:  pytest tests/test_autopilot_spine.py -> 6 passed
GOTCHA: every state-mutating test MUST set RLDECK_PROJECT_ROOT (s14 ghost) - the fixture is the spine
LESSON: drive turns through from_llm_dict/convert_to_llm, not raw dataclasses - tests survive schema churn

### 049 - dispatch/guardrail tests + delete-run fix
ROOT:   execute_confirmed_action called mm.delete_run (nonexistent) -> AttributeError on confirmed delete
FIX:    inline sed mm.delete_run -> mm.delete_training_run (line 1697); + one-gate dispatch/guardrail tests
ANCHOR: inline sed 'mm\.delete_run('
SMOKE:  pytest dispatch -> gate routes/rejects unknown, delete pauses for confirmation
GOTCHA: the GATE path (_tool_delete_run) was already correct; only the confirmed-execute path was broken

### 050 - async-lane fix + TUI quarantine + delete regression
ROOT:   pytest-asyncio absent -> async tests had no runner; frozen-TUI tests broke collection
FIX:    asyncio.run wrappers (plugin-independent lane); addopts += --ignore=tests/tui; +confirmed-delete regression test
ANCHOR: cat> tests/test_autopilot_dispatch.py rewrite; sed '--strict-markers"'
SMOKE:  pytest spine+dispatch -> 11 passed
LESSON: asyncio.run keeps the cheap lane self-contained - immune to the s2 plugin-absent-inert scar

### NOT done (deliberate)
- 6 core-test collection errors (agents/core/features/training) -> ROADMAP s9 (PyO3/TF env debt, Phase 1)
- confirmed-delete regression mocks MetadataManager + _find_output_dir -> no real run / output dir touched

## 2026-06-16 - patches 052-053 (Context Management panel + summaries)

### 052 - Context Management panel (three-mode Workshop mount)
ROOT:   /manifest had a data path but no UI; the eviction-half frontier needed the panel.
FIX:    added 'context' as a third Workshop center mode (button + ternary branch) rendering ContextPanel; ContextPanel = single-column foldable sections (Instructions w/ inline /system_prompt edit, Files/Skills reserved, Chat manifest w/ resize handles, Compactions) + header token composition % bar; 6s auto-poll + autopilot-activity event, no refresh button.
ANCHOR: usePersistentState<"dashboard" | "studio">; Preset Studio</button>; onStopRun={handleStop} + the studio ternary close; the PresetStudio import line.
SMOKE:  three buttons render; Context Management shows the panel full-width; header shows 5,502 tokens; instructions editable via POST /system_prompt (applies next turn, no restart).
GOTCHA: first mount wrapped the panel INSIDE the studio branch (wrong) - reverted. /context returns tokens as an OBJECT {system_prompt,conversation,total}, not a number. .center-column is a bounded flex column, so the panel root must be flex:1;min-height:0;overflow-y:auto (NOT height:100%) to scroll.
LESSON: probe the live endpoint shape AND the parent layout CSS before styling - the assembled view lied twice (mount placement, token type).

### 053 - GET /api/autopilot/summaries (Compactions section)
ROOT:   the Compactions section had no backend read.
FIX:    list_summaries(session_id) in store_cleanup (mirrors context_manifest's connect() pattern) -> manager.get_summaries() -> GET /api/autopilot/summaries; panel Compactions section consumes it.
ANCHOR: def context_manifest(session_id):; return context_manifest(self._session_id); return {"items": get_manager().get_context_manifest()}.
SMOKE:  curl /summaries -> {"items": []} (session under the 24k fold threshold; correct, not a failure).
GOTCHA: summaries CREATE TABLE has NO in_context column though the assembler SELECTs s.in_context (s9 debt) - list_summaries avoids it.
LESSON: confirm a column exists on disk before SELECTing it.

### NOT done (deliberate)
- n_ctx surfacing + budget gauge + suspend floor -> ROADMAP s8/s9 (n_ctx not surfaced; LLM server down -> unverifiable now).
- compact-now endpoint + autopilot-header compact/suspend controls -> ROADMAP s8.
- token memo (per-turn %), Files index, Skills section, evict/restore/pin endpoints -> ROADMAP s8.

## 2026-06-17 - patch 057 (LLM panel Start fix)

### 057 - LLM panel Start hung on 'starting', never POSTed
ROOT:   startServer/stopServer called setLogLines, but useServerLog() returns [logLines, clearLog] (no setter) -> ReferenceError aborted the handler before fetch().
FIX:    removed the 5 dead setLogLines(...) calls (line-based, indentation-safe).
ANCHOR: substring 'setLogLines(' x5.
SMOKE:  reload panel -> click Start -> spawn watcher sees /bin/sh -c ./llama-server; panel goes Online; useServerLog streams llama.cpp output.
GOTCHA: a backend curl to /server/start ALWAYS worked - the bug was frontend-only; the browser Console named it in one click. A passing backend probe != the UI works.
LESSON: for a 'panel/button fails' report, reproduce the UI path (Console/Network) before trusting an equivalent curl.

### NOT done (deliberate)
- serverState never times out of 'starting'; orphan-lockout/empty-log; [system] msgs dropped -> ROADMAP s9.
- patches 055 (orphan-takeover, wrong cause) + 056 (dup const) reverted + removed.

## 2026-06-17 - patches 059-068 (n_ctx budget gauge + token honesty + chat scroll)

### 059 - GET /api/llm/server/props
ROOT:   n_ctx never surfaced in the autopilot layer (budget gauge blocked).
FIX:    route reads llama.cpp :8080 /props (stdlib urllib in asyncio.to_thread), returns {running,n_ctx}; n_ctx=None when server down.
ANCHOR: @router.post("/server/start")
SMOKE:  curl /api/llm/server/props -> {"running":true,"n_ctx":65536}
GOTCHA: no httpx/requests in the api pkg -> stdlib; base via RLDECK_LLAMA_URL (default :8080). Port hardcode OK; only n_ctx VALUE must stay real.

### 060 - evict/restore liveness
ROOT:   _tool_evict_context flipped store rows only; live _session_history + _last_prompt_tokens untouched -> evicted bodies re-sent next round, count rebounded ~5k.
FIX:    _refresh_active_context() rebuilds _session_history from load_active_context + resets _last_prompt_tokens (mirrors maybe_compact_history); called by evict + restore.
ANCHOR: async def _tool_evict_context ; return {"evicted"...}
SMOKE:  evict active 18k tool_result -> /context 33509 -> 15590, manifest=evicted, no rebound.
LESSON: a store-only context mutation is invisible to the live loop until _session_history is rebuilt - the count lied until refresh.

### 061 - schema-aware estimate
ROOT:   estimate_tokens blind to ~2.5k TOOL_SCHEMAS floor -> total jumped when source flipped estimate<->server_exact.
FIX:    count_text(json.dumps(TOOL_SCHEMAS)) folded into estimate_total + a tools field (24 schemas -> 2544 tok).
ANCHOR: _exact = getattr(... ; "estimate_total": sys_toks + chat_toks,

### 062 - live header token counter
ROOT:   TokenCounter fetched only on refreshKey (missed panel evicts/compaction) -> stale until reload.
FIX:    5s /context poll; dropped '~'; fixed 'tokensens' typo.
ANCHOR: setTokens(d.tokens)).catch ; ~{tokens.total...} tokensens

### 063 - ContextPanel budget gauge
ROOT:   header showed instructions:chat ratio, no n_ctx budget; source check =="exact" always false (backend returns server_exact).
FIX:    used/n_ctx gauge (gpct), threshold tick, /server/props fetch, threshold from localStorage; source-label fix.
ANCHOR: type Tokens ; .cm-bar CSS ; budget gauge pending n_ctx
GOTCHA: compact_threshold lives in localStorage rldeck_ap_inference (per-request), not backend.

### 064/065/066 - REVERTED (chat-scroll false starts)
ROOT:   misdiagnosed remount autoscroll twice (didMount guard, then near-bottom guard).
FIX:    reverted + removed; superseded by 067.
LESSON: see 067.

### 067 - chat scroll restore-after-history
ROOT:   /history loads async AFTER mount -> restoring scrollTop on mount hit an EMPTY container (clamped to top); content-load then fired the smooth scroll.
FIX:    restore once when messages first appear (instant, rAF); smooth only on later updates and only if near bottom; position+intent in sessionStorage.
ANCHOR: chatEndRef.current?.scrollIntoView({ behavior: "smooth" }); <div className="ap-conversation">
SMOKE:  probe (065) showed scrollTop climbing 6011->8172; after fix, position holds across tab switch.
LESSON: restore-on-mount restores into NOTHING when content loads async - wait for content. Probe the DOM lifecycle, don't re-patch the symptom (cost ~3 rounds).

### 068 - header polish + Section persist
ROOT:   3-segment gauge confusing; estimate/msg-counter noise; gauge blank when server down; sections reset on remount; slim header border.
FIX:    readout 'X tokens | compaction N | max n_ctx (P% of max)'; single used-fill + threshold tick; server-down note; Section open-state in localStorage by title; removed cm-header border.
ANCHOR: cm-sub line ; gpct(tk.conversation) ; .cm-header { ; useState(!!defaultOpen)

### NOT done (deliberate)
- autopilot-header gauge + 'compact now' button + suspend -> ROADMAP s8 (next frontier)
- compaction spinner + thousands toggle + 'compaction @' label -> ROADMAP s9
- server-down note flicker; live input counter; cross-panel threshold sync -> ROADMAP s9

## 2026-06-18 - patches 070-083 (autopilot compact-now + visual-expand compaction container)

### 070 - POST /compact + one connector-build path
ROOT:   no on-demand compaction; connector built only inside the SSE loop.
FIX:    /compact -> maybe_compact_history; _build_connector shared by loop + endpoint.
ANCHOR: async def _run_agent_loop( ; @router.get("/summaries")
SMOKE:  curl -X POST /compact -> {"ok":true}

### 071 - autopilot-header budget gauge + compact-now button
FIX:    BudgetGauge (used/n_ctx + threshold tick, reuses /server/props) + compact button in the session bar.
ANCHOR: // Inline tool call frame in conversation ; <TokenCounter refreshKey={tokenRefresh} />

### 072 - /compact returns compacted bool + button feedback
ROOT:   no-op fold read as "broken".
FIX:    /compact -> {compacted}; CompactButton spinner/check/no-op tooltip; gauge spacing.

### 073 - compact-now forces a fold
ROOT:   a manual button mirroring the auto-threshold is pointless.
FIX:    maybe_compact_history(force=) bypasses the soft threshold.
LESSON: a "do X now" action must do what the automatic trigger won't.

### 074 - forced fold tightens keep_recent
ROOT:   keep_recent=20000 ~= session size -> no foldable middle.
FIX:    force -> keep_recent=min(keep_recent,4000).
GOTCHA: crude fixed window; retire for "keep N whole turns" (s9).

### 075 - rename Token Budget -> Thinking Budget
FIX:    label rename (was mislabeled vs the context gauge).

### 076 - VISUAL-EXPAND backend
FIX:    history_ui (tagged timeline + covers ranges) + load_folded_range (UI dicts) + /history_ui + /folded_range.
GOTCHA: UI dicts dodge unported store_db._message_from_row.

### 077 - in-chat compaction container
ROOT:   folded summary rendered as a raw "[System: Summary...]" message.
FIX:    restore reads /history (turns+frames) + /history_ui (ranges); CompactionContainer w/ show-original.

### 078 - restore from the assembler (durability)
ROOT:   _restore_from_store used load_turns (raw) -> folds LOST across restart.
FIX:    restore via load_active_context (summaries-aware).
LESSON: restore must reassemble via the assembler, not raw turns.

### 079 - compaction token counts
FIX:    history_ui adds folded_tokens + summary_tokens for the Nk->Mk header.

### 080 - container redesign
ROOT:   grey container; unicode rendered literally; 4-row button; no markdown.
FIX:    sticky header + sticky full-width bottom button + markdown + token-delta header; fixed bare-JSX unicode.
GOTCHA: unicode in bare JSX text renders literally - wrap in {"\uXXXX"} or a JS string.

### 081 - agent-authored compaction title
FIX:    summarizer emits "TITLE:" first line; history_ui peels it into a title field. New folds only.

### 082 - live chat refresh after compact
FIX:    extracted reloadHistory(); called on mount + after compact-now.

### 083 - MessageBubble rules-of-hooks fix
ROOT:   useMemo ran AFTER early returns; 082's list-replace reused an instance across a role change -> hook flip -> crash.
FIX:    moved useMemo above all early returns; removed the misplaced one.
LESSON: every hook before any conditional return; list-replace + positional keys exposes the violation.

### 084 - checkout doc merge-patch
FIX:    ROADMAP s4/s8/s9/s3 + READ_FIRST s14 hooks scar.

### NOT done (deliberate)
- tail pull-back / keep-whole-turns; no-op-compact chat message; dup cleanup button; Files index -> ROADMAP s9
- suspend control (compute_suspend_floor); Input Rows reorder -> baton 012

## 2026-06-18 - patches 085-093 (context pin/recall/agent keep-from + panel pin UI)

### 085 - whole-turn deterministic cut
ROOT:   find_cut_point for/else fallback left cut at the raw token index (mid-turn) when no forward UserMessage existed; the folded side leaned on the 528/530 assembly heal to DROP orphan pairs.
FIX:    backward-snap the fallback to the nearest UserMessage <= i (fold ends on a complete turn); retired the forced keep_recent=4000 -> 0 (force now folds to the whole-turn floor).
ANCHOR: "else:\\n cut = i\\n break"; "keep_recent = min(keep_recent, 4000)"
SMOKE:  find_cut_point on a tail whose last turn has no trailing UserMessage -> cut lands on a UserMessage.
LESSON: the baton OVERSTATED the bug - find_cut_point already snapped+pulled-back; only the for/else fallback leaked. Code contradicts a CLAIM -> code wins.

### 086 - agent keep-from seam (dormant)
FIX:    pure resolve_effective_cut(messages, candidate, proposed) + injected choose_keep_from hook on compact_messages (default None = exact prior behavior).
ANCHOR: "def find_cut_point("; compact_messages import line, signature, cut_idx guard.
SMOKE:  resolve_effective_cut protects-only (snap to turn start; clamp to (0,candidate)).

### 087 - LLM keep-from resolver
FIX:    _choose_keep_from in maybe_compact_history - same connector, temp-0 prompt over the last ~20 foldable turns, parses "KEEP-FROM: <index>"; opts.agent_keep_from default-on; deterministic fallback; logs when it protects.
ANCHOR: the compact_messages(...) call block.
GOTCHA: the summary is computed FROM the cut region, so the cut must be fixed BEFORE summarizing -> keep-from is its own step, NOT piggybacked on the summarizer (revised mid-session after reading compact_messages).

### 088 - pin setter + tools
ROOT:   manifest reported pinned but nothing flipped it; agent asked to pin -> substituted evict (no pin tool existed).
FIX:    set_pinned (store_files) + pin_context/unpin_context tools through execute_tool. The assembler already honors pinned over fold(0) AND evict(2), so the setter alone gives end-to-end protection.
SMOKE:  set_pinned guards empty/missing ids (isolated store).

### 089 - recall_turn tool
FIX:    read_turns (pure read by id) + recall_turn tool - returns content as a tool_result, no state change, folds away normally (0.7). The "peek once" path; pin is the "keep" path.
SMOKE:  read_turns guards empty/missing ids.

### 090 - persist useResizable height
ROOT:   useResizable was pure useState(initial) -> ContextPanel container heights reset every mount.
FIX:    init from localStorage cm_resize_<key>, write on mouseup; call sites pass keys.
SMOKE:  drag taller, refresh, height sticks.

### 091 - /pin /unpin /restore endpoints
FIX:    POST endpoints through execute_tool (one gate) for the panel buttons; TurnIdsRequest model.
ANCHOR: '@router.get("/manifest")'
SMOKE:  curl /pin {turn_ids:[]} -> {pinned:0}.

### 092 - ContextPanel pin UI
FIX:    pin/unpin + restore-on-evicted buttons per manifest row, a dedicated Pinned container, hover-id (title); module-level apMutate posts then refresh + dispatch autopilot-activity.
ANCHOR: useResizable def; thead; row tr; preview td; colSpan={5}(x2); Chat Section.

### 093 - chat resync on activity/turn-end
ROOT:   evict/restore/pin/compaction not reflected in the chat -> stale "[evicted from context]".
FIX:    reloadHistory listener on autopilot-activity (gated !streaming) + reload at SSE "done".
ANCHOR: mount reloadHistory useEffect; 'case "done": {'
GOTCHA: get_history returns id-less LLM dicts; chat ids are synthetic h<i> -> bubble-level id features (pin/evict/hover-id) need history_ui as the chat source (next frontier).

### NOT done (deliberate)
- bubble three-dot kebab menu + evicted-preview + hover REAL id -> needs history_ui-as-chat-source refactor -> ROADMAP s8 (next frontier).
- sortable manifest columns -> ROADMAP s8.
- four panel settings reset on system reboot -> localStorage looks correct; likely browser clear-on-exit -> VERIFY next reboot -> ROADMAP s9.
- hard-limit (n_ctx) restore guard -> blocked on compute_suspend_floor -> ROADMAP s9.

## 2026-06-19 - patches 095-099 (settings persistence -> server)

### 095 - settings.json DEFAULT_SETTINGS seed
ROOT:   panel settings (model/log/inference) lived only in browser localStorage -> wiped on browser close/reboot; no server home.
FIX:    seeded autopilot_inference / autopilot_ui / autopilot_clipboard groups into DEFAULT_SETTINGS (additive, nothing reads them yet).
ANCHOR: "    # Sound / notification system"
SMOKE:  import DEFAULT_SETTINGS; assert 3 groups present + defaults intact.
GOTCHA: groups stored nested, but the 097 hook uses flat keys -> nested seed sits unused until the restructure re-splits (logged s9).

### 096 - startup_layout/fav off the rldeck_settings_v1 shadow
ROOT:   fav written to the localStorage shadow by the star but to the server by SettingsTab's dropdown; App.tsx read the shadow -> split-brain + lost on browser wipe.
FIX:    App.tsx + LoadLayoutDialog read/write startup_layout via /api/settings.
ANCHOR: the localStorage.getItem("rldeck_settings_v1") blocks (3 across 2 files).
SMOKE:  grep shadow refs gone from both files.

### 097 - usePersistentState rewritten server-backed
ROOT:   hook persisted to localStorage -> all keyed settings (model, serverlog rows/font/collapsed/scroll) wiped on browser close.
FIX:    module cache + one shared GET + full-blob read-modify-write PUT, debounced, persists only on explicit set() (load-gate), cross-component notify. Same [state,set] signature -> zero call-site edits.
ANCHOR: full-file rewrite (no anchor; .bak + git-clean recovery).
SMOKE:  no localStorage.(get|set)Item calls; /api/settings GET+PUT present.
GOTCHA: first smoke grepped the bare word "localStorage" and matched the COMMENT -> false negative; fixed to grep localStorage\.(get|set)Item.
LESSON: a verify regex that matches a comment lies exactly like an assembled view - grep the call, not the word.

### 098 - inference opts off rldeck_ap_inference localStorage
ROOT:   input rows + thinking toggle (+ temp/top-p/max-tokens) persisted only to localStorage; two more readers (AutopilotPanel:204, ContextPanel:93) read the same key for the compaction threshold.
FIX:    inferenceOpts -> server-backed hook; both threshold readers -> /api/settings (also fixes the cross-panel threshold sync).
ANCHOR: useState init block, persist effect, the two try/JSON.parse threshold lines, the cn import.
SMOKE:  no localStorage rldeck_ap_inference anywhere; hook wired (1).
GOTCHA: had to migrate ALL readers atomically - leaving line 204 / ContextPanel:93 would regress the threshold to stale/default.

### 099 - delete_on_interrupt off the shadow
ROOT:   WorkshopTab.handleStop read delete_on_interrupt from the rldeck_settings_v1 shadow -> the Settings-panel toggle never reached the stop path; last shadow reader.
FIX:    read from /api/settings (await; handleStop already async).
ANCHOR: the localStorage.getItem("rldeck_settings_v1") line.
SMOKE:  grep rldeck_settings_v1 across frontend/src -> none.

### NOT done (deliberate)
- ContextPanel cm_sec_open_* / cm_resize_* still direct localStorage -> restructure phase / ROADMAP s9.
- rldeck_ap_sound localStorage duplicates server sound_* -> ROADMAP s9.
- nested 095 seed groups vs flat hook keys -> reconcile during restructure -> ROADMAP s9.
- slider-knob shrink (trivial CSS) -> queued.

## 2026-06-19 - patches 100-101 + inline (chat-panel visual restructure)

### inline (sed/append, no patch file)
- relabel: "Include in saved chats &amp; clipboard" -> "Include in clipboard" (AutopilotPanel ~641).
- slider knobs: app-wide input[type=range] custom thumb (11px) in index.css - was the browser's native default thumb (only accent-color was set, no custom thumb rule).
- compaction font: removed hardcoded fontSize:12 from the CompactionContainer outer div so it inherits .ap-conversation.

### 100 - Chat Font control
ROOT:   no control for chat font; compaction hardcoded 12 while bubbles were 10 (mismatch, screenshot).
FIX:    chat_font_size added to InferenceOpts + DEFAULT_INFERENCE; "Chat Font" slider; fontSize applied to .ap-conversation (cascades to bubbles + compaction). Persists in the rldeck_ap_inference blob (server-backed).
ANCHOR: "compact_threshold: number;\\n}"; "compact_threshold: 24000,\\n};"; ap-conversation ref+onScroll; "{/* Thinking mode */}".
SMOKE:  grep -c chat_font_size -> 6.
GOTCHA: bubbles didn't follow it - .ap-msg-bubble had its own font-size:10px shadowing the inherited cascade (fixed in 101).

### 101 - bubble font sync + default
ROOT:   .ap-msg-bubble hardcoded font-size:10px overrode the inherited Chat Font; only compaction followed the slider.
FIX:    .ap-msg-bubble font-size -> inherit (follows .ap-conversation = the slider, matching compaction); default chat_font_size 12 -> 10.
ANCHOR: "max-width: 90%; font-size: 10px; line-height: 1.6;"; "chat_font_size: 12,".
SMOKE:  grep bubble inherit + default 10.
LESSON: a verify grep matching a comment lies like an assembled view - grep the call, not the bare word (097 false negative).

### NOT done (deliberate)
- UI section reorg (move Input Rows + serverlog controls) -> ROADMAP s9 restructure frontier.
- "Behavior" container removal -> parked (string absent in frontend/src), needs user pointer -> s9.

## 2026-06-19 - patches 103-123 (chat-panel UX + settings integrity + agent name) [condensed]

103 LLM model boot-clobber: stop overwriting saved pick with list[0]; restore via [models,lastModelName] effect.
104 Input Rows -> UI group relabel; sweep dead autopilot_ui seed (re-seeded -> see 108).
105 Guardrails folded into a collapsed <details>.
106 usePersistentState merges saved object over defaults (no undefined-on-new-field).
107 Removed empty Behaviour section header.
108 Dropped inert autopilot_inference/ui/clipboard groups from settings.py DEFAULT_SETTINGS.
109 settings PUT deep-merges incoming over disk (was full overwrite).
110 hook PUTs only deltas (_pending), not whole cache.
111 SettingsTab Save PUTs only edited keys.
112 LLM endpoint control moved Settings -> LLM server panel (flat key, hook-owned).
113 Settings split into Identity (User ID) + Hardware; nav aligned.
114 Surface current session name via /session 'current'.
115 Session-name + click-to-rename header (re-key via /session/save).
116 Reorder chat settings (thinking on top); fold unlimited into budget slider; drop Top-P UI; relabel Compact.
117 Trim 'Compact at' label; persist settings-open + move hook above early return; remove thinking-budget bright bg (inline).
118 Move click-to-rename into the AUTOPILOT header.
119 Auto-width the session-name field.
120 Configurable agent name in header (default Alice) + Identity setting; fix name-button 22px overlap.
121 agent_name default + inject 'Your name is <name>' into the LLM system message (read from settings.json each turn).
122 Indent markdown lists inside chat bubbles (ol/ul markers were outside).
123 [DIAGNOSTIC] log compaction decision (current/threshold/exact/est) - compaction auto-fold bug OPEN, see FOLLOWUP_015.

### NOT done (deliberate)
- Compaction auto-fold fix -> needs the /context branch (FOLLOWUP_015 frontier).
- UI container + serverlog pull, mode dropdown (needs backend), session manager, settings.json/ui_config.json consolidation -> FOLLOWUP_015 open items.

## 2026-06-19 - patch 124 (autopilot context bloat: root-cause + fix)

### 124 - context_manifest agent tool returns in-context turns only
ROOT:   store_cleanup.context_manifest has NO in_context filter -> returns EVERY
        turn incl. folded (126 vs 36 in-context). ~15k tok dumped to the LLM per
        call; 3 stored results (session Testsession msgs 8/18/26) froze 11-13k each
        -> 43k context. This (NOT compaction) was the FOLLOWUP_015 "won't fold" bug.
FIX:    _tool_context_manifest filters in_context!=0 (folded omitted); panel
        /manifest endpoint untouched (keeps the full view for transparency).
ANCHOR: return {"items": context_manifest(self._session_id)}
SMOKE:  manifest result 126->36 items, 14955->4202 tok; context back to ~28k.
GOTCHA: preview is ALREADY capped [:80] - the whale was ITEM COUNT (folded history),
        not field size. Probe-first stopped a no-op preview patch.
LESSON: Settle a token-gap by MEASURING - tokenize each piece with the server's own
        /tokenize and replay the exact /v1/chat/completions payload. count_message
        undercounts dense JSON tool results ~45%; server_exact is truth.

### Diagnostics this session (no patch - logged to ROADMAP s9)
- count_message undercounts JSON tool results ~45% (24111 est vs 41260 real).
- keep-from resolver over-protects -> fold no-op (42->42 with _choose_keep_from,
  42->31 without); keep_recent=20000 too large + in estimate-space vs server gate.

### NOT done (deliberate)
- per-turn token column in manifest panel -> FOLLOWUP_016 frontier.
- keep-from advisory guard + keep_recent in server-exact space -> s9 / 016.
- count_message JSON fix; ephemeral manifest results (0.7) -> s9 / 016.
- evict the 3 stale whales (Testsession msgs 8/18/26) -> user/agent action.

## 2026-06-20 - patches 125-134 (autopilot context UX: ephemeral sweep, token surfacing, scroll, layout persistence, budget keystone)

### 125 - chat input editable while streaming
ROOT:   textarea disabled on `streaming` -> couldn't pre-type during a run.
FIX:    textarea disable -> `!enabled` only; send keeps its streaming guard.
ANCHOR: disabled={!enabled || streaming || !!pendingConfirm}
SMOKE:  live - type while the agent streams; send still gated.

### 126 - ephemeral introspection sweep (0.7)
ROOT:   context_manifest / run-summary results lingered + stacked turn-to-turn -> the 43k whale.
FIX:    EPHEMERAL_TOOLS + append_message hook (keep-latest mid-turn, full collapse at turn-end); store_files.live_tool_result_ids maps tool_call_id->event_id; reversible evict.
ANCHOR: def append_message ; logger.warning("[spine] save_turns failed
SMOKE:  isolated store - 2 manifest results -> newest live -> both evicted at turn-end.
LESSON: lingering read-only results are an EVICTION problem (recent window), not a compaction one.

### 127 - unify Context Management headers
FIX:    Section count badge + green tokens/% stacked right (Meta); 'tokens' not 'tok'; pinned thead; smaller table rows; Files/Skills 'empty'; compaction fold/char metric.
ANCHOR: full rewrite (.bak pre127).

### 128 - chat scroll instant-while-streaming + onWheel (superseded by 130)
ROOT:   smooth autoscroll animation fought wheel-up.
FIX:    behavior streaming?auto:smooth + onWheel detach (onWheel removed in 130).
ANCHOR: scrollIntoView({ behavior: "smooth" }) ; chat_font_size }} onScroll={

### 129 - per-turn token_count + real summary/folded tokens
FIX:    save_turns writes count_text(content)->token_count; context_manifest surfaces it (computed fallback for NULL); list_summaries adds summary_tokens + SQL SUM folded_tokens.
ANCHOR: INSERT INTO chat_turns(...) ; for eid, seq, role, ... ; "preview": prev, "length": len(b),
SMOKE:  isolated store - manifest[0].token_count > 0.
GOTCHA: pre-129 folds report folded_tokens 0 (their per-turn counts predate the column).

### 130 - chat scroll interrupt fix
ROOT:   80px 'at bottom' band - fast streaming re-pinned within it so wheel-up never registered; the added onWheel was clobbered by onScroll on the same gesture.
FIX:    drop onWheel; position-only detach; threshold 80 -> 16.
ANCHOR: onWheel={(e) => ... }} ; < 80
LESSON: a scroll guard that 'fails once' is a threshold/animation race - read the handler interplay, don't re-patch (067 redux).

### 131 - Context panel token rendering
FIX:    sortable Chat tokens column; grey pinned tokens (subset, excluded from total); compaction folded->summary tokens; dark .cm-mini-btn pin/restore.
ANCHOR: full rewrite (.bak pre131).

### 132 - section open-state server-backed
ROOT:   cm_sec_open_* in localStorage, wiped on app exit -> sections re-open on cold start.
FIX:    usePersistentState(`rldeck_cm_open_${title}`) -> /api/settings.
ANCHOR: const _k = `cm_sec_open_${title}` ; cm-sec-head onClick

### 133 - resize heights server-backed
FIX:    useResizable -> usePersistentState; live drag local, one debounced PUT on mouseup.
ANCHOR: function useResizable(initial: number, key: string) {

### 134 - get_context_status agent tool (budget keystone)
FIX:    cheap bounded tool - used/breakdown/source/compact_threshold/headroom/n_ctx (+pct_of_max, near_hard_limit); n_ctx via routers.llm.get_server_props; threshold from settings.json. Through the one gate; NOT ephemeral.
ANCHOR: "get_status": self._tool_get_status, ; get_status schema block ; async def _tool_context_manifest
SMOKE:  execute_tool("get_context_status",{}) returns used_tokens/n_ctx; schema registered.

### NOT done (deliberate)
- protected-recent gauge band (needs keep_recent surfaced) -> ROADMAP s9
- bubble kebab + evicted/folded labeling in chat (history_ui-as-chat-source, 083 risk) -> s8 Phase 2
- Files container (loaded_files_in_context port) -> Phase 5/6
- compute_suspend_floor hard guard + per-result size cap -> ROADMAP s9
- keep-from over-protect / keep_recent sizing -> ROADMAP s9

## 2026-06-21 - patches 136-146 (context-budget guard + OOM hardening + settings/run-gallery UX)

### 136 - turn-end size cap for oversized tool results
ROOT:   non-ephemeral tool whales (file reads / get_training_log) lingered across turns, bloating context.
FIX:    _sweep_oversized_results at turn-end evicts non-ephemeral tool results > RESULT_SIZE_CAP_TOKENS (8000) via the eviction path.
ANCHOR: "def append_message", "self._sweep_ephemeral_results(keep_latest=False)"
SMOKE:  isolated-store: under-cap skip + over-cap select both exercised.
GOTCHA: size via count_text(str(content)), not count_message (the ~45% JSON undercount would let whales evade the cap).
LESSON: live_tool_result_ids already filters pinned+in_context=1, so reusing it makes the cap pinned-safe for free.

### 137 - pre-call hard-context floor guard
ROOT:   soft compaction let context climb to the VRAM cliff; keep-from over-protect made forced folds no-op.
FIX:    in maybe_compact_history, above hard_context_floor (28000) escalate to force+keep_recent=0 AND bypass _choose_keep_from.
ANCHOR: "keep_head = int(opts.get", "if not force and current <= threshold:", "choose_keep_from=(_choose_keep_from if opts.get"
GOTCHA: n_ctx is NOT the limit - the server OOMs on VRAM (~33k) far below n_ctx (65536); the floor is EMPIRICAL.
LESSON: force now bypasses keep-from for compact-now too (the s9 'advisory under budget' fix).

### 138 - usePersistentState retries a failed settings load
ROOT:   on reboot the frontend loads before uvicorn serves /api/settings; the catch set _loaded=true with an empty cache -> every key pinned to default for the session.
FIX:    bounded retry (12 x 700ms) on a failed GET instead of locking defaults.
GOTCHA: compact_threshold survives reboot via AutopilotPanel's own fetch, which masked the hook-level race.
LESSON: 'resets on reboot but not refresh' + multiple hook-backed values resetting = a load-time fetch race.

### 139 - move log-strip controls into chat settings
FIX:    Log Rows/Font moved LLMServerTab -> AutopilotPanel (shared rldeck_serverlog_* keys; strip stays driven).
GOTCHA: LLMServerTab apLog* state now unused -> sweep (s9).

### 140 - UI container
FIX:    4 controls into one collapsible UI container below the clipboard toggles; persisted rldeck_ap_ui_open; Log Rows max=10.

### 141 - settings-panel polish
FIX:    UI container symbol; Guardrails <details> -> controlled chevron header (no native left arrow, top separator, rldeck_ap_guard_open); compact UI rows.
GOTCHA: a 2nd <details> exists -> match the whole guardrails block by its unique style, not a bare </details>.

### 142 - hard_context_floor setting
FIX:    hard_context_floor in InferenceOpts + DEFAULT_INFERENCE (28000) + a 'Hard floor' slider; backend (137) reads it.
NOTE:   order compact_threshold <= hard_floor <= VRAM cliff; user's compact_threshold=37000 sits ABOVE the ~33k cliff.

### 143 - run-detail action buttons to own row
FIX:    Resume/Fine-tune/Load Preset/Folder/Delete -> wrapping row below the run name; X top-right; no overlap on narrow.
GOTCHA: div-balance - close run-detail-header after name+X, open detail-actions-top as a sibling, drop the old header-close.

### 144 - dark checkboxes + preset tooltip
FIX:    .rt-checkbox appearance:none + dark bg + accent-checked + custom checkmark; preset tag gains full-path title tooltip.

### 145 - drop preset-path tag, render metadata tags
FIX:    removed the redundant cut-off preset-path tag (leaf duplicated Algorithm); render run.tags as accent chips.

### 146 - run config-identity tags
FIX:    RunDetailPanel fetches GET /api/runs/{run_id} -> resolved_config; short tags (net/perception/ruleset/buffer/seed + curr/vec/lineage) w/ tooltips.
GOTCHA: resolved_config key names vs Pydantic aliases (ruleset_settings vs ruleset_params) - verify vs real JSON; chips are conditional so a missing field omits.

### NOT done (deliberate)
- proactive-seam push proposal (frontier item 2) -> needs a push channel (Phase 5) -> ROADMAP s8.
- compute_suspend_floor as an n_ctx fraction -> WRONG (VRAM is the cliff) -> ROADMAP s9.
- dead components/RunGallery.tsx (785L) sweep -> ROADMAP s9.

## 2026-06-23 - patches 147-149 (kebab backend prerequisites + dead-file sweep)

### 147 - sweep dead components/RunGallery.tsx
ROOT:   785L top-level RunGallery.tsx unimported since workshop/RunGallery went live (dual same-named files).
FIX:    git rm components/RunGallery.tsx; workshop/RunGallery.tsx (767L) is the live one.
ANCHOR: n/a (file delete).
SMOKE:  grep -rn "components/RunGallery" frontend/src -> no importer; workshop file intact.
GOTCHA: the no-ref verify grep FALSE-X'd: it matched WorkshopTab's `./RunGallery` (resolves to workshop/, the LIVE file) because the filter keyed on matched-file path, not resolved import target. Delete was correct; verdict was wrong.
LESSON: a no-ref grep filtered by matched-file path can't tell two same-named files apart - filter by the resolved import target; never let a red verdict auto-proceed to apply.

### 148 - history_ui turn dicts emit event_id/pinned/in_context/state/preview
ROOT:   history_ui SELECTed event_id/pinned but dropped them from the emitted turn dict; kebab (pin/evict/restore/recall + real id + evicted-preview) needs them.
FIX:    additive - turn dict gains event_id, pinned, in_context, state (live|evicted|folded), preview[:80].
ANCHOR: the out.append({"seq": float(seq), "kind": "turn", ...}) block.
SMOKE:  history_ui()[turn] carries {event_id,pinned,in_context,state,preview}.
LESSON: enrich emission from fields the query ALREADY has before reaching for new joins.

### 149 - history_ui emits tool turns (tool_calls + tool_call_id/is_error)
ROOT:   history_ui dropped tool_result rows into generic turns w/ no pairing data, so it could not replace /history as the chat source (tool frames would vanish).
FIX:    widen turn SELECT (+thinking,+tool_calls_json); branch by role - assistant carries tool_calls list, tool_result carries tool_call_id+is_error. Inert until the frontend consumes it.
ANCHOR: turn SELECT, row unpack, the post-148 enriched append block.
SMOKE:  real session - history_ui asst turns carry tool_calls, tool_result turns carry tool_call_id (36 asst / 15 tool verified).
GOTCHA: tool_calls_json is a LIST for assistant rows, a DICT for tool_result rows (per _message_from_row) - decode differs by role.

### NOT done (deliberate)
- frontend reloadHistory rebuild onto /history_ui (the kebab UI itself) -> next session; it's the 083 hooks-before-return risk, deferred to a fresh session w/ devtools open. ROADMAP s8 Phase 2.

## 2026-06-23 - patches 152-174 (kebab UI + evicted design - frontend frontier)

### 152 - reloadHistory single-sources from /history_ui
ROOT:   chat was built from /history (id-less LLM dicts, synthetic h<i>); kebab needs real event_id keys.
FIX:    reloadHistory reads /history_ui only (turns+tool frames+compaction); real event_id keys (dedup-suffixed); Message gains eventId/state/pinned.
SMOKE:  browser - bubbles render identically, tool frames intact, no hook crash.
LESSON: switch a render source in isolation (no UI change) so a hook-order crash is unambiguous.

### 153 - bubble three-dot kebab (pin/unpin/restore)
FIX:    MessageBubble gains onAction + a kebab menu; menuOpen useState placed FIRST (before any early return, 083).
ANCHOR: MessageBubble signature, system early-return, default return, the map call site.
GOTCHA: a no-ref verify on a same-named file can false-X; abort-guard added when default markup wasn't yet read.

### 154-158 - kebab polish
FIX:    154 absolute top-right + brighter; 155 opaque dropdown bg (#23272f) + user paddingRight; 156 lift open-state to parent (one-at-a-time) + outside-click close; 157 open bubble zIndex 30 (dropdown above lower bubbles); 158 onMouseDown stopPropagation so re-click toggles closed.
LESSON: a doc mousedown-close fires BEFORE button onclick - stop propagation on mousedown, not just click, or the toggle reopens.

### 159 - /evict endpoint + Evict menu item
FIX:    POST /evict mirrors /restore (evict_context); kebab Evict on live unpinned turns. recall deferred (read-peek, no endpoint).

### 160-161 - seq/tokens header + tool-bubble kebab (TDZ fix)
ROOT:   160 referenced the kebab var before its declaration (it sat after the system return, tool return is earlier) -> 'cannot access lexical declaration kebab before initialization', black screen.
FIX:    161 relocated the kebab var ABOVE the tool early-return; added history_ui token_count, header 'seq N | X tok', tool-bubble kebab, narrowed frame.
GOTCHA: a const used across multiple early-return branches must be declared before the FIRST branch that uses it. Dry-run now asserts ki<ti (kebab index before tool index).
LESSON: JS TDZ - a `const` referenced before its line throws; placement matters across branch returns, not just hook order.

### 162-174 - evicted design + tool container styling (iterated on the user's eye)
FIX:    evicted tool/chat dimmed + EVICTED tag; stub -> kind only; tag unified into ONE EvictedTag component (162-174); tool container orange < arrow + full width + subtle yellow frame; dots in a fixed right column (rows width:100%); tag centered via symmetric padding.
ROOT:   tool arrow rendered ABOVE the frame because .ap-msg--tool CSS sets flex-direction:column (l918) - inline display:flex inherited column; fixed with inline flexDirection:row (170).
LESSON: a frontend symptom that resists 2+ patches means the CSS CLASS is fighting the inline style - grep the class rule BEFORE patching again (the s14 assembled-view-lied scar, frontend CSS edition). Cost ~3 extra rounds on the arrow.
LESSON: duplicated inline styles drift - extract a shared component (EvictedTag) the moment a style appears in 2+ places.

### NOT done (deliberate)
- recall_turn kebab action -> deferred (read-peek, not a mutation verb; better as inline 'preview folded') -> ROADMAP s9.
- evicted/folded labeling for FOLDED (in_context=0) turns -> only evicted handled -> ROADMAP s9.
- ContextPanel jump-to-message buttons (pinned/compactions) + Files panel -> NEW scope, Files is Phase 5/6 placeholder -> ROADMAP s9.
- dup-cleanup action -> ROADMAP s8 Phase 2 tail.

## 2026-06-23 - patches 175-185 (Context Management panel: tokens, sort, sticky, jump-to-seq, structured compactions)

### 175 - compaction grey Meta tokens
ROOT:   Compactions Section jammed token math into the count string ("0 -> 1,221"); arrow wrapped to a second line; no Meta header like other sections.
FIX:    Added grey prop to shared Meta; Compactions gets a grey Meta header (summary-token total, subset of Chat); per-fold delta relabeled folded N -> summary M.
ANCHOR: function Meta({ tokens, pct, sub }) ; <Section title="Compactions"
GOTCHA: "0 ->" half is the s9 token_count NULL bug on pre-129 folds, not a layout bug.

### 176 - pinned grey Meta + state column sortable
FIX:    Pinned Section grey Meta (subset of Chat); Chat state column header made sortable.
ANCHOR: <Section title="Pinned" ; <th>role</th><th>state</th>
GOTCHA: shipped a SHARED sortKey across Chat+Pinned - bug, split in 179.

### 177 - state-sort fix + sticky th + Tools line + preview width
ROOT:   comparator did (av-bv) on strings -> NaN -> state sort no-op; tool-schema tokens (~3k) had no row so header total didn't reconcile.
FIX:    localeCompare for string keys; sticky th; grey "Tool schemas" Section (tk.tools); preview fills width (max-width:0;width:100%).
ANCHOR: const av = sortKey === "tokens" ; .cm-table th { ; <Section title="Files"
LESSON: header total = system_prompt + conversation + TOOLS; tool schemas are real tokens with no chat/instructions home.

### 178 - sticky bg + pinned sortable
FIX:    pinned table sortable headers; derived sortedPinned. (sticky bg still wrong - see 179/180.)
GOTCHA: still shared sortKey - both tables moved together (real bug).

### 179 - independent chat/pin sort + sticky flush attempt
ROOT:   one sortKey/sortDir drove both tables.
FIX:    useSort() hook -> chatSort + pinSort independent; dropped cm-scroll top padding.
ANCHOR: const [sortKey, setSortKey] ; .cm-scroll { overflow: auto; padding

### 180 - sticky opacity fix (the real one) + border-collapse separate + fixed arrow slot
ROOT:   th had opacity:0.5 which halves its BACKGROUND too -> "transparent" header through 3 patches; border-collapse:collapse drops sticky th bg in Chromium.
FIX:    dim th via color not opacity; border-collapse:separate; arrow in a fixed-width inline-block slot (no column reflow).
ANCHOR: .cm-table th { opacity: 0.5 ; .cm-table { ... border-collapse: collapse
LESSON: opacity on an element fades its bg; for an opaque sticky header dim the TEXT via color, never opacity.

### 181 - jump-to-seq
FIX:    ContextPanel seq cell dispatches window CustomEvent ap-jump-to-seq; chat useEffect listener queries convRef [data-seq] + scrollIntoView + flash. Wrapped each MessageBubble in a data-seq div.
ANCHOR: const convRef = useRef ; {messages.map(msg => (
GOTCHA: ContextPanel takes no props -> window event is the cross-component channel; folded turns have no data-seq (handled in 184).

### 182 - structured compaction view (applied, committed with checkout)
FIX:    Compactions flat list -> sortable table (compSort) with L-tag badges + expandable fold rows lazy-loading /folded_range.
ANCHOR: const chatSort = useSort(); ; summaries.map((s) =>
GOTCHA: shipped with a React.Fragment that crashed (183) - flagged the risk but should have grepped the import first.

### 183 - hotfix React.Fragment -> named Fragment (black screen)
ROOT:   ContextPanel imports named hooks only, no React namespace; React.Fragment = ReferenceError -> black screen.
FIX:    add Fragment to the react named import; React.Fragment -> Fragment.
ANCHOR: import { useCallback, ... } from "react" ; <React.Fragment
LESSON: grep the import block before using a symbol; this file has no React.* available.

### 184 - compaction table polish + fold-jump
FIX:    dropped arrow col; whole range is the jump link; lvl after range; "summary tokens" label (it's the summary's own size, not a delta); full-width detail; fold jump targets the CompactionContainer via data-fold-from (folded turns have no bubble).
ANCHOR: <th ...>lvl ; function CompactionContainer ; querySelector(`[data-seq=
GOTCHA: jump from a fold row must land on the compaction CONTAINER (data-fold-from), not the folded seq (no bubble exists).

### 185 - table clamp + wrapping detail/foldturn
ROOT:   blanket white-space:nowrap on shared .cm-table th,td widened the table past the panel -> headers + content overflowed right.
FIX:    table-layout:fixed + max-width:100%; cm-detail-cell override (white-space:normal) + cm-foldturn/cm-detail word-break+overflow-wrap.
ANCHOR: .cm-table { width: 100% ; .cm-foldturn { ; .cm-detail {
LESSON: a layout symptom that resists 2+ width tweaks is a shared CSS class fighting intent - grep the class (3rd time this session).

### NOT done (deliberate)
- token_count backfill for "?" folded column (pre-129 NULLs) -> next session, ROADMAP s9 + baton 021.
- draggable column-width resize -> ROADMAP s9.
- compute_suspend_floor -> RESOLVED by decision (hard_context_floor is the empirical floor; n_ctx-fraction would never fire) -> ROADMAP s9.

## 2026-06-24 - patches 186-190 (token_count backfill + dup-cleanup tool + Context panel unified sections)

### 186 - token_count backfill (one-off)
ROOT:   pre-129 folds had NULL chat_turns.token_count -> list_summaries.folded_tokens summed to 0 -> "?" in the Compactions folded column.
FIX:    standalone maintenance script: SELECT NULL rows, count_text(content), UPDATE; idempotent (AND token_count IS NULL guard); RLDECK_PROJECT_ROOT-aware.
SMOKE:  152 rows backfilled, NULL remaining=0; /summaries shows real folded_tokens incl. the 18839 whale (seq 1-107).
GOTCHA: python patches/NN.py puts patches/ on sys.path - needs sys.path.insert(0, ROOT) for apps imports (s14 ghost, missed first run).
LESSON: a DB-mutating one-off needs no .bak/--revert if it only fills NULLs idempotently - the guard IS the safety.

### 187 - cleanup_duplicates tool + /cleanup_dupes endpoint
ROOT:   context_manifest.is_duplicate_of flagged dups since 042 but nothing ever evicted them (latent context bloat).
FIX:    _tool_cleanup_duplicates reads the manifest, filters live + flagged + unpinned, delegates to _tool_evict_context (one algorithm). Schema + dispatch + POST /cleanup_dupes mirroring /evict. Reversible, pinned-safe, folded-safe (state=="live" guard).
ANCHOR: evict_context wrapper opener; dispatch evict line; _tool_evict_context def; /evict route.
SMOKE:  /cleanup_dupes -> {evicted:0, note:"no live duplicates"} (context mostly folded; correct no-op); cleanup_duplicates in TOOL_SCHEMAS (29).
GOTCHA: first cut had \\' inside a single-quoted py string -> unterminated literal; reworded to drop the apostrophe (heredoc-escape hazard, s1).
LESSON: flagged-but-inert data is a footgun - wire the action when the flag ships, or log it loud as owed.

### 188 - token-relationship badges (superseded by 189)
FIX:    blue "sums to total" / grey "within chat" badges to distinguish summands (instructions/tools/chat) from chat-subsets (pinned/compactions). Reverted to indentation in 189.
LESSON: a badge states a relationship; indentation SHOWS it - prefer structure over labels when the hierarchy is spatial.

### 189 - Context panel unified sections + tool_count
ROOT:   count slot held mixed kinds (description/state/count); tool schemas greyed like a chat-subset though it is a sibling summand; no tool count surfaced.
FIX:    /context += tool_count (len(TOOL_SCHEMAS)); item-count headers everywhere (1 source / N tools / 0 files / 0 skills / N turns / N pinned / N folds); indent prop on Section; Files/Skills zeroed Metas (0 tokens / 0% of context); uniform 32px header min-height; dropped the 188 tag styles.
ANCHOR: Section signature/CSS; Meta tag removal; the 7 Section heads.
SMOKE:  panel shows unified counts; header total reconciles 1002+3144+9776=13922; tool count 29.
LESSON: the count column must hold ONE kind of thing (item counts) or the panel reads ragged.

### 190 - move Pinned below Chat (block reorder)
ROOT:   JSX order was Pinned->Chat->Compactions; indented Pinned floated ABOVE its parent.
FIX:    byte-neutral block move: capture Pinned <Section> (incl. blank-line separator), reinsert before Compactions. Order now Chat->Pinned->Compactions.
ANCHOR: PINNED_OPEN/CHAT_OPEN/COMP_OPEN single-line finds; length-drift + order asserts guard the move.
GOTCHA: first cut joined </Section> + next-open as one literal - real bytes have a BLANK LINE between sections (\\n\\n); cat -A found it. Anchor on separate single lines, not the joined boundary.
LESSON: never hand-write the whitespace BETWEEN two anchor lines - capture span by open-to-open and let the separator ride along.

### NOT done (deliberate)
- per-tool listing in Tool schemas section (per-tool schema-token table) -> ROADMAP s9 (cheap, buildable now, informs whether a tool store is worth it).
- tool store (enable/disable/group tools) -> Phase 4+ (needs the ToolRegistry substrate first; building against the hardcoded TOOL_SCHEMAS list = sand).
- Instructions sub-container for system-prompt + future mode/ruleset prompts -> when /context emits mode_prompt/ruleset_prompt fields (Phase 4/7).
- Files (loaded_files_in_context port) -> Phase 5/6; Skills (skill port) -> Phase 4.

### 191 - ROADMAP s9 debt strikes + Phase 4 tool-store item
ROOT:   checkout 186-190 resolved 3 s9 items (backfill/dup/folded) + opened the tool-store question; roadmap not yet reconciled.
FIX:    s9 += resolved-strikes (backfill "?", dup-cleanup, FOLDED-by-design) + per-tool-listing owed (7 tool groups named) + Instructions sub-container note; s8 Phase 4 += tool-store-on-registry bullet (rides ToolRegistry, not before it).
ANCHOR: "## 9. LOOSE ENDS (live debt)"; the Phase 4 "store (the dev-center analog)" line.
SMOKE:  +2433 chars, both anchors x1; the 29 tools grouped (context-mgmt 8 / run-inspect 6 / run-lifecycle 4 / live-train 1 / presets 6 / system 3 / status 1), schema cost flat (max 293 = 9%).
LESSON: a token "problem" settled by MEASUREMENT - schema cost is flat, no whale; a tool store is a FOCUS/security play, not a token win.

### docs (no patch number) - agentcore extraction plan
- AGENTCORE_EXTRACTION.md: plan-of-record for extracting the agentic core as a shared package both apps depend on (supersedes the copy-port strategy). API surface DISK-VERIFIED against dev_center_ref/code/. Key findings: the event bus already exists (AgentLoop.subscribe/emit); ref copies have a 1-space indent corruption - port from the live tree.
- RLDECK_LEARNINGS_FOR_DEVCENTER.md += dup-cleanup section (now the upstream half of the bidirectional merge manifest).
- AUTOPILOT_PORT_PLAN.md resynced (186); FOLLOWUP_022 redirects Phase 4 -> extraction.

## 2026-07-05 - patches 192-193 (H4: agentkern adoption - purge + swap)

### 192 - H4 double-port purge
ROOT:   host originals of ephemeral-sweep/size-cap/keep-from/dup-cleanup (126/136/086/087/187) already merged into agentkern H3; both firing = double eviction
FIX:    deleted from autopilot_manager.py (schema entry, sweeps, append_message hook, keep-from closure+kwarg, dispatch+tool); router /cleanup_dupes kept (thin gate delegate)
ANCHOR: exact-text blocks + span(start,end); back-to-front deletion
SMOKE:  4 asserts (schema/EPHEMERAL/size-cap/tool absent), grep count 0

### 193 - fork core -> agentkern swap
ROOT:   fork (1605L) diverging from agentkern; extraction s6 step 4
FIX:    import rewrite (store_*->agentkern.*, history->session_store, tokenizer/compaction/agent_types), maybe_compact_history -> sync agentkern compact_messages via asyncio.to_thread (model_config from connector.server_url), codec.py -> services/autopilot_codec.py, fork package deleted
ANCHOR: module-path MAP longest-first; compact block start/end
SMOKE:  manager constructs TF-free; live server 200s on manifest/summaries/history_ui/compact; Testsession loads (93 msgs)
GOTCHA: codec had a RELATIVE import the MAP missed; compact_messages lives in agentkern.ai_client NOT store_compaction; upstream list_sessions returns dicts (fork: strings) -> host unwraps; agentkern db_path needed AGENTKERN_DB_PATH override (main.py sets it - pre-restart server wrote a stray 'default' session + .craftwerk/session_store.db)
LESSON: an API-shape change upstream (str->dict) crashes the FRONTEND, not the backend - re-verify every consumer of an upstreamed symbol, not just the import

### NOT done (deliberate)
- 194 hygiene service (sweeps/size-cap via AgentLoop instance, EPHEMERAL set extension) -> ROADMAP s8 Phase 4; SWEEPS CURRENTLY OFF
- 195 registry adoption + TOOL_SCHEMAS delete + propose-staging verify -> Phase 4
- harness inherit (H4 step 5) -> s8
- TITLE-prompt (081) + async summarizer lost in sync compact -> s9 upstream items
- live agent-turn end-to-end verify -> next session first task
