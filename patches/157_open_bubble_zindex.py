#!/usr/bin/env python3
"""157: open-menu bubble raises its z-index above sibling bubbles so the dropdown isn't overlapped by lower bubbles' dots."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
TGT = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre157.bak"

OLD = '    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative", paddingRight: 22 }}>'
NEW = '    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative", paddingRight: 22, zIndex: menuOpen ? 30 : "auto" }}>'

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return
    src = TGT.read_text()
    if src.count(OLD) != 1:
        print(f"ABORT (nothing written): bubble-div anchor matched {src.count(OLD)}x (want 1)"); return
    out = src.replace(OLD, NEW)
    if DRY:
        print("DRY RUN OK (check): 1 anchor; open bubble -> zIndex 30, closed -> auto")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True); BAK.write_text(src); TGT.write_text(out)
    print("APPLIED (check): open-menu bubble lifted above siblings (zIndex 30)")

main()
