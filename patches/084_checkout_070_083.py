#!/usr/bin/env python3
"""084: checkout 070-083 doc merge-patch - ROADMAP s4 baseline + s8/s9/s3 + READ_FIRST s14 hooks scar."""
import sys, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
BAK_DIR = ROOT / "docs/.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

ROADMAP = ROOT / "docs/ROADMAP_V2.md"
READF   = ROOT / "docs/READ_FIRST_CLAUDE.md"

S4_OLD = "; Section open-state persisted."
S4_NEW = ('; Section open-state persisted.\n'
          '- **Compact-now + visual-expand compaction container (SHIPPED 070-083):** POST `/compact` '
          'force-folds past the soft threshold (`maybe_compact_history(force=)`, 073/074); one `_build_connector` '
          'shared by the loop + endpoint (070); autopilot-header BudgetGauge + compact-now button w/ feedback '
          '(071/072); `Token Budget`->`Thinking Budget` (075); `/history_ui` (tagged timeline) + `/folded_range` '
          '(on-demand folded raw, 076); in-chat CompactionContainer - sticky header/footer, markdown, '
          'folded->summary token delta, agent-authored TITLE (077/079/080/081); restore via `load_active_context` '
          'so folds are DURABLE across restart (was raw `load_turns`, 078); live chat refresh after compact (082); '
          'MessageBubble hooks-first crash fix (083).')

S8_OLD = "### Phase 2 - Context spine: EVICTION half (FRONTIER)"
S8_NEW = ("### Phase 2 - Context spine: EVICTION half (FRONTIER)\n"
          "**[070-083 SHIPPED: compact-now (force) + autopilot-header gauge/button + the dev-center visual-expand "
          "compaction container (history_ui/folded_range, sticky container, agent title) + restore-from-assembler "
          "durability. REMAINING: suspend control (compute_suspend_floor), tail pull-back (whole turns), dup-cleanup, "
          "Files index.]**")

S9_OLD = "**Bugs (carried from V1 - confirm on disk, s11):**"
S9_NEW = ("**New debt (checkout 070-083, compaction container):**\n"
          "- Tail can drop a half-turn: `find_cut_point` snaps to a UserMessage but rldeck relies on the 528/530 "
          "assembler heal to DROP orphan call/result pairs -> a fold can leave a partial turn. Port dev-center's "
          "self-contained pull-back (keep pairs whole at cut time) + a 'keep >=1 complete turn' floor; retire the "
          "crude forced keep_recent=4000 (074).\n"
          "- Manual compact with nothing to fold only updates the button tooltip; should also push a one-line system "
          "message to the chat.\n"
          "- Duplicate turns FLAGGED (`context_manifest.is_duplicate_of`) but never evicted - owed a user/agent "
          "'clean up duplicates' action (reversible; NEVER auto-evict, 0.4/0.7).\n"
          "- Files section is a reserved placeholder (`loaded_files_in_context` unported, Phase 5/6); tool results "
          "(get_run_summary/details) are NOT files (a file = a read/written path via extract_file_ops).\n"
          "- Agent TITLE only on NEW folds (081); pre-081 summaries show 'Compacted'.\n\n"
          "**Bugs (carried from V1 - confirm on disk, s11):**")

S3_OLD = "eviction+gauge+token-honesty shipped 037-068 (doc LAGGING - eviction/gauge/n_ctx sections owed)"
S3_NEW = ("eviction+gauge+token-honesty+compact-now+visual-expand container shipped 037-083 (doc LAGGING - "
          "eviction/gauge/n_ctx/container/tails sections owed)")

SCAR_OLD = "## 15. Addendum"
SCAR_NEW = ("- A React hook (useMemo/useState/etc.) placed AFTER an early return is a latent crash, not a style nit "
            "- it survives until the message list is REPLACED wholesale and React reuses a component instance across "
            "a role change (different hook count) -> 'Rendered fewer/more hooks than expected', black screen. ALL "
            "hooks go before ANY conditional return. Surfaced only when a live refresh (reloadHistory) swapped the "
            "list with positional keys (083).\n\n## 15. Addendum")

FILES = [
    (ROADMAP, BAK_DIR / "ROADMAP_V2.md.pre084.bak", [
        ("s4 baseline: compact-now/container", S4_OLD, S4_NEW, 1),
        ("s8 Phase 2 shipped note", S8_OLD, S8_NEW, 1),
        ("s9 new debt block", S9_OLD, S9_NEW, 1),
        ("s3 concept ledger bump", S3_OLD, S3_NEW, 1),
    ]),
    (READF, BAK_DIR / "READ_FIRST_CLAUDE.md.pre084.bak", [
        ("s14 hooks scar", SCAR_OLD, SCAR_NEW, 1),
    ]),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        for target, bak, _e in FILES:
            if bak.exists():
                shutil.copy2(bak, target); print(f"{CHECK} REVERTED {target.name}")
            else:
                print(f"{CROSS} no .bak for {target.name}")
        return

    staged = []
    for target, bak, edits in FILES:
        src = target.read_text(); out = src
        for label, old, new, want in edits:
            got = out.count(old)
            if got != want:
                print(f"{CROSS} ABORT (nothing written): [{target.name}] '{label}' x{got}, expected x{want}"); return
            out = out.replace(old, new, 1)
        staged.append((target, bak, src, out, len(edits)))

    if mode == "--dry-run":
        for target, _bak, src, out, n in staged:
            print(f"{GLASS} [{target.name}] {n} anchors matched, +{out.count(chr(10)) - src.count(chr(10))} lines")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    for target, bak, _src, out, n in staged:
        shutil.copy2(target, bak); target.write_text(out)
        print(f"{CHECK} APPLIED {target.name}: {n} edits (.bak -> {bak.name})")

if __name__ == "__main__":
    main()
