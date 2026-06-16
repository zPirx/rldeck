#!/usr/bin/env python3
"""patch044: checkout roadmap move - eviction half shipped 037-042 into s4 baseline; re-mark Phase 2; log s9 debt."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs/ROADMAP_V2.md"
BAK = ROOT / "docs/.bak/ROADMAP_V2.md.pre044.bak"

A_P2 = "### Phase 2 - Context spine: EVICTION half (FRONTIER)"
P2_ADD = ("\n**SHIPPED 037-042 (eviction half done):** store_files.evict_turns/restore_evicted + reads; "
          "store_cleanup.context_manifest v0 (state + is_duplicate_of dedup); evict_context/restore_context/"
          "context_manifest agent tools through the one gate. Remaining frontier -> the Context Management "
          "React panel (s2 decision, 043) + manifest token/in_assembler fields (needs _message_from_row) + "
          "drop_turns (needs set_turn_status_range, s9).\n")

A_S4 = "- SSE tool-calling loop"
S4_ADD = ("- **Context eviction overlay (SHIPPED 037-042):** store_files.evict_turns/restore_evicted + "
          "evicted_stubs/evicted_turn_ids (in_context=2 + stub; restore verbatim); store_cleanup.context_manifest "
          "v0 (per-turn state + is_duplicate_of dedup); evict_context/restore_context/context_manifest tools "
          "routed through the one execute_tool gate.\n")

A_S9 = "**New debt (checkout 030-036):**"
S9_ADD = ("**New debt (checkout 037-043):**\n"
          "- drop_turns is spec-only - needs `set_turn_status_range` (the hide/status family, unported); "
          "context_manifest defers the destructive cleanup family until it lands.\n"
          "- manifest token/in_assembler/staleness fields deferred - need the assembler's `_message_from_row` "
          "(probe queued in baton 007).\n"
          "- no pin setter: context_manifest reports `pinned` but nothing flips it yet (context hygiene 0.7).\n"
          "- `context-management.md` eviction section now LAGGING - impl shipped (037-042) but the doc was not "
          "updated this session; bump its s3 ledger row + write the eviction section next session.\n"
          "- the 006 baton's \"unstub active_restore_ceiling\" was WRONG (that stub is the snapshot-restore "
          "ceiling, not eviction) - left stubbed; corrected in baton 007.\n\n")

def main(argv):
    mode = argv[1] if len(argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text()); print("\u2705 REVERTED from %s" % BAK.name)
        else:
            print("\u274c ABORT (nothing written): no .bak")
        return
    src = TARGET.read_text()
    if "SHIPPED 037-042 (eviction half done)" in src:
        print("\u274c ABORT (nothing written): checkout move already present - idempotent stop"); return
    edits = [(A_P2, A_P2 + P2_ADD, "Phase 2 header"),
             (A_S4, S4_ADD + A_S4, "s4 SSE bullet"),
             (A_S9, S9_ADD + A_S9, "s9 new-debt header")]
    for anchor, _, label in edits:
        n = src.count(anchor)
        if n != 1:
            print("\u274c ABORT (nothing written): anchor [%s] found %d times (want 1)" % (label, n)); return
    out = src
    for anchor, repl, _ in edits:
        out = out.replace(anchor, repl, 1)
    if mode == "--dry-run":
        print("\U0001f50d 3 anchors matched x1; +%d lines" % (out.count("\n") - src.count("\n")))
        print("\u2705 DRY RUN OK"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); TARGET.write_text(out)
    print("\u2705 APPLIED: s4 baseline + Phase 2 re-mark + s9 debt; .bak -> %s" % BAK.name)

main(sys.argv)
