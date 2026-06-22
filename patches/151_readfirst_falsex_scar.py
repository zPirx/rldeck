#!/usr/bin/env python3
"""151: READ_FIRST s14 scar - a no-ref grep filtered by matched-file path FALSE-X's on same-named files."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
TGT = ROOT / "docs/READ_FIRST_CLAUDE.md"
BAK = ROOT / "docs/.bak/READ_FIRST_CLAUDE.md.pre151.bak"

ANCHOR = """- A verify grep that matches a COMMENT or doc line lies exactly like an assembled view - the 097 smoke grepped
  the bare word "localStorage" and matched the hook's own comment ("replaces the old localStorage impl") ->
  false "still present". Grep the CALL/symbol (e.g. localStorage\\.(get|set)Item), not the bare word."""

INSERT = """

- A no-ref sweep grep filtered by MATCHED-FILE path can't tell two same-named files apart - a delete-check for
  components/RunGallery.tsx FALSE-X'd because it matched WorkshopTab's `./RunGallery` import, which RESOLVES to
  the sibling workshop/RunGallery.tsx (the live file), not the dead top-level one. Filter by the RESOLVED import
  target, not where the match was found. And NEVER let a red dry-run/verify verdict auto-proceed to apply - the
  delete was correct but the verdict was a false alarm I should have read before running the apply (147)."""

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return
    src = TGT.read_text()
    if src.count(ANCHOR) != 1:
        print(f"ABORT (nothing written): s14 anchor matched {src.count(ANCHOR)}x (want 1)"); return
    out = src.replace(ANCHOR, ANCHOR + INSERT)
    if DRY:
        print("DRY RUN OK (check): s14 scar appended after the 097 localStorage-comment scar (anchor 1x)"); return
    BAK.parent.mkdir(parents=True, exist_ok=True); BAK.write_text(src); TGT.write_text(out)
    print("APPLIED (check): READ_FIRST_CLAUDE.md s14 += false-X same-named-file scar")

main()
