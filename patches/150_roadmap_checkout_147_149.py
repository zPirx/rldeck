#!/usr/bin/env python3
"""150: ROADMAP_V2 merge-patch for checkout 147-149 (history_ui kebab backend prereqs + RunGallery sweep)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
TGT = ROOT / "docs/ROADMAP_V2.md"
BAK = ROOT / "docs/.bak/ROADMAP_V2.md.pre150.bak"

# s9: mark the dead RunGallery sweep RESOLVED (it was listed as live debt)
S9_OLD = "- dead duplicate components/RunGallery.tsx (785L, NOT imported; workshop/RunGallery.tsx is live) - sweep."
S9_NEW = "- [SWEPT 147] dead components/RunGallery.tsx (785L) removed; workshop/RunGallery.tsx live."

# s9: add the new kebab-frontend debt + the false-X verify scar, under the 136-146 header block's first bullet
S9_ANCHOR = "**New debt (checkout 136-146, budget guard + OOM + UX):**"
S9_INSERT = ('**New debt (checkout 147-149, history_ui as chat source):**\n'
             '- history_ui is now a COMPLETE chat source (turns+tool frames+compaction+kebab fields, 148/149) but\n'
             '  the frontend reloadHistory STILL reads /history for chat (history_ui only borrows compaction\n'
             '  containers). The kebab UI (pin/evict/restore/recall bubble menu + evicted/folded labeling) needs\n'
             '  reloadHistory repointed onto /history_ui - the 083 hooks-before-return risk; do it in a fresh\n'
             '  session with devtools open. Backend is READY; only the frontend rebuild remains.\n'
             '- a no-ref verify grep filtered by matched-file path FALSE-X\'d on two same-named files (147); filter\n'
             '  by resolved import target, never auto-apply past a red verdict (READ_FIRST s14 scar added).\n\n')

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return
    src = TGT.read_text()
    for label, a in (("s9-sweep", S9_OLD), ("s9-anchor", S9_ANCHOR)):
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return
    out = src.replace(S9_OLD, S9_NEW).replace(S9_ANCHOR, S9_INSERT + S9_ANCHOR)
    if DRY:
        print("DRY RUN OK (check): s9 sweep->RESOLVED + new 147-149 debt block inserted (2 anchors 1x)"); return
    BAK.parent.mkdir(parents=True, exist_ok=True); BAK.write_text(src); TGT.write_text(out)
    print(f"APPLIED (check): ROADMAP_V2.md s9 updated (sweep resolved + kebab-frontend debt logged)")

main()
