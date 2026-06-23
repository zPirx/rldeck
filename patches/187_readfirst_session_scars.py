#!/usr/bin/env python3
"""Bank 3 frontend scars from checkout 175-185 into READ_FIRST s14."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "docs/READ_FIRST_CLAUDE.md"
CK = "\u2705"; CX = "\u274c"

SCARS = """- `opacity` on an element fades its BACKGROUND too, not just its text - a sticky header with opacity:0.5 looks
  "transparent" no matter the bg color. For an opaque sticky header dim the TEXT via `color`, never `opacity` (180;
  3 wasted patches chasing the bg color while opacity was the cause).
- A file that imports NAMED hooks only (`import { useState } from "react"`) has NO `React` namespace - `React.Fragment`/
  `React.memo` throw ReferenceError -> black screen. Grep the import line; use named `Fragment` (183; flagged the risk
  but shipped it anyway in 182 - grep, don't caveat).
- A blanket `white-space: nowrap` on a SHARED `th,td` rule widens the whole table past its container -> headers and
  content overflow right. A layout symptom that resists 2+ width tweaks is a shared CSS class fighting intent: grep the
  class, override per-cell (185; third shared-class-overriding-intent fix this session, extends the s4a CSS scar).
"""

ANCHOR = ("- Duplicated inline styles DRIFT - the moment a style block appears in 2+ render paths, extract ONE shared component (EvictedTag). Per-element copies diverge under iteration and never look unified.\n")

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        bak = ROOT / "docs/.bak/READ_FIRST_CLAUDE.md.pre187.bak"
        if not bak.exists(): print(f"{CX} ABORT (nothing written): no .bak"); return
        F.write_text(bak.read_text()); print(f"{CK} REVERTED READ_FIRST_CLAUDE.md"); return
    src = F.read_text()
    if src.count(ANCHOR) != 1:
        print(f"{CX} ABORT (nothing written): anchor x{src.count(ANCHOR)} (expected 1)"); return
    new = src.replace(ANCHOR, ANCHOR + SCARS)
    if dry: print(f"{CK} DRY RUN OK - 1 anchor, 3 scars to append"); return
    bak = ROOT / "docs/.bak/READ_FIRST_CLAUDE.md.pre187.bak"
    bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(src); F.write_text(new)
    print(f"{CK} APPLIED READ_FIRST_CLAUDE.md - 3 frontend scars added to s14 (.bak saved)")

if __name__ == "__main__":
    main()
