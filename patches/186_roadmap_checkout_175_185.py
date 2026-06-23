#!/usr/bin/env python3
"""Checkout 175-185: roadmap s8 Phase 2 tail SHIPPED + s9 new debt (backfill, col-resize, suspend-floor resolved)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "docs/ROADMAP_V2.md"
CK = "\u2705"; CX = "\u274c"

NEW_DEBT = """**New debt (checkout 175-185, Context Management panel UX):**
- The "?" in the Compactions "folded" column = `list_summaries.folded_tokens` sums `chat_turns.token_count`,
  NULL on pre-129 folds -> 0 -> "?". A one-off backfill (walk NULL rows, `count_text(content)`, UPDATE) fixes
  historical folds; new folds already self-heal. NEXT SESSION (designed, not yet written).
- Draggable column-width resize (preview/range) deferred - needs table-layout:fixed + per-column width state +
  drag handle; the row-height useResizable does not cover it.
- `compute_suspend_floor` RESOLVED BY DECISION (not code): `hard_context_floor` (137/142) IS the empirical
  VRAM-safe floor; an n_ctx-fraction floor would never fire (OOM ~33k << n_ctx 65536). Do not build a second one.
- Duplicate patch numbers on disk: 175_roadmap_*/175_compaction_*, 176_readfirst_*/176_pinned_* (prior checkout's
  artifacts collided with this session's) - harmless, sweep opportunistically.
- 2 pre-existing console warnings still open (carried 020): ContextPanel.tsx missing list key; WorkshopTab setState-in-render.

"""

EDITS = [
    # s8 Phase 2: append the Context-UX tail to the SHIPPED 152-174 line's tail note
    ("REMAINING: recall inline-preview, FOLDED labeling, sortable manifest columns, suspend control (compute_suspend_floor), dup-cleanup, Files index, ContextPanel jump-to-message.]**",
     "REMAINING: recall inline-preview, FOLDED labeling, dup-cleanup, Files index.]**\n"
     "**[175-185 SHIPPED: Context Management panel UX - compaction+pinned grey Meta token reconcile (+Tool-schema row); state column string-sort fix; sticky opaque headers (opacity-was-halving-bg) + fixed arrow slot; independent chat/pin sort (useSort); JUMP-TO-SEQ (manifest seq/range -> chat scroll via window event + data-fold-from for folds); structured Compactions table (sortable, L-tag, expandable folded-range drill); table-width clamp + prose wrap. compute_suspend_floor RESOLVED by hard_context_floor (s9). REMAINING: token_count backfill (the '?' folded col), draggable column resize, recall inline-preview, FOLDED labeling, dup-cleanup.]**",
     1),
    # s4 baseline: one line for the panel UX work
    ("- **Context manifest hygiene (SHIPPED 124):**",
     "- **Context Management panel UX (SHIPPED 175-185):** compaction/pinned grey Meta token reconcile + Tool-schema row (header total = sys+chat+tools); string-sort fix; sticky opaque headers + fixed arrow slot; independent chat/pin sort (useSort hook); jump-to-seq (manifest -> chat scroll, window event, data-fold-from for folds); structured sortable Compactions table with L-tags + folded-range drill; table clamp + prose wrap.\n- **Context manifest hygiene (SHIPPED 124):**",
     1),
    # s9: insert the new-debt block at the top of LOOSE ENDS
    ("## 9. LOOSE ENDS (live debt)\n\n",
     "## 9. LOOSE ENDS (live debt)\n\n" + NEW_DEBT,
     1),
]

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        bak = ROOT / "docs/.bak/ROADMAP_V2.md.pre186.bak"
        if not bak.exists(): print(f"{CX} ABORT (nothing written): no .bak"); return
        F.write_text(bak.read_text()); print(f"{CK} REVERTED ROADMAP_V2.md"); return
    src = F.read_text()
    for old, _n, c in EDITS:
        got = src.count(old)
        if got != c: print(f"{CX} ABORT (nothing written): anchor x{got} (expected {c}): {old[:55]!r}"); return
    new = src
    for old, rep, _c in EDITS: new = new.replace(old, rep)
    if dry: print(f"{CK} DRY RUN OK - {len(EDITS)} anchors matched"); return
    bak = ROOT / "docs/.bak/ROADMAP_V2.md.pre186.bak"
    bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(src); F.write_text(new)
    print(f"{CK} APPLIED ROADMAP_V2.md - s8 Phase 2 tail SHIPPED + s4 baseline + s9 new debt (3 edits, .bak saved)")

if __name__ == "__main__":
    main()
