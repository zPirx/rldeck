#!/usr/bin/env python3
"""176: READ_FIRST s14 scar - a frontend symptom resisting 2+ patches means a CSS CLASS is overriding the inline style; grep the class first."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
TGT = ROOT / "docs/READ_FIRST_CLAUDE.md"
BAK = ROOT / "docs/.bak/READ_FIRST_CLAUDE.md.pre176.bak"

ANCHOR = '''- Reset-on-reboot-but-not-on-refresh for hook-backed settings is a load-time FETCH RACE: the frontend can come up before uvicorn serves /api/settings, and a catch that sets loaded=true with an empty cache pins every key to its default for the session. Retry the failed load (bounded); never lock empty defaults. (Distinct from the older browser-clear cause - probe which.)'''

INSERT = '''

- A frontend layout symptom that resists 2+ inline-style patches means a CSS CLASS is overriding the inline style - GREP the class rule before patching again. The tool arrow rendered ABOVE its frame through several patches because .ap-msg--tool sets flex-direction:column (index.css); the inline display:flex inherited column. Fixed instantly once the class was read (inline flexDirection:row). The assembled view lied - read the .css, not just the .tsx (s4a, frontend CSS edition).
- A `const` referenced before its declaration line throws a TDZ error ('cannot access X before initialization'), not undefined - placement matters across early-return BRANCHES, not just hook order. A kebab var used in the tool early-return but declared after the system return crashed to a black screen; the dry-run now asserts the declaration index precedes the first using-branch index.
- Duplicated inline styles DRIFT - the moment a style block appears in 2+ render paths, extract ONE shared component (EvictedTag). Per-element copies diverge under iteration and never look unified.'''

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return
    src = TGT.read_text()
    if src.count(ANCHOR) != 1:
        print(f"ABORT (nothing written): s14 anchor matched {src.count(ANCHOR)}x (want 1)"); return
    out = src.replace(ANCHOR, ANCHOR + INSERT)
    if DRY:
        print("DRY RUN OK (check): 3 s14 scars appended (CSS-class-fights-inline, TDZ across branches, extract-shared-component)")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True); BAK.write_text(src); TGT.write_text(out)
    print("APPLIED (check): READ_FIRST s14 += 3 frontend scars")

main()
