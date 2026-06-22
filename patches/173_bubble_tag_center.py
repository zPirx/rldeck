#!/usr/bin/env python3
"""173: evicted bubble flex baseline -> center so EvictedTag aligns like in the tool header (both parents now align-items:center)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre173.bak"

OLD = '                    alignItems: msg.state === "evicted" ? "baseline" : undefined,'
NEW = '                    alignItems: msg.state === "evicted" ? "center" : undefined,'

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        PANEL.write_text(BAK.read_text()); print("REVERTED"); return
    src = PANEL.read_text()
    if src.count(OLD) != 1:
        print(f"ABORT (nothing written): anchor matched {src.count(OLD)}x (want 1)"); return
    out = src.replace(OLD, NEW)
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 1 anchor; bubble evicted flex -> center (matches tool header)")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); PANEL.write_text(out)
    print("APPLIED OK: evicted tag centered in bubble (consistent with tool header)")

main()
