#!/usr/bin/env python3
"""165: evicted content = kind only (was emptied in 164); drop '[evicted: seq N - ' wrapper, keep the kind word."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
SC = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"
BAK = ROOT / "docs/.bak/store_compaction.py.pre165.bak"

OLD = '''            if in_ctx == 2 and not pinned:
                content = ""'''
NEW = '''            _kind = "tool" if role == "tool_result" else role
            if in_ctx == 2 and not pinned:
                content = _kind'''

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        SC.write_text(BAK.read_text()); print("REVERTED"); return
    src = SC.read_text()
    if src.count(OLD) != 1:
        print(f"ABORT (nothing written): anchor matched {src.count(OLD)}x (want 1)"); return
    out = src.replace(OLD, NEW)
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 1 anchor; evicted content = kind only")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); SC.write_text(out)
    print("APPLIED OK: evicted bubble shows the kind")

main()
