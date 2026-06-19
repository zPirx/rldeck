#!/usr/bin/env python3
"""130: fix chat autoscroll interrupt - drop the clobbering onWheel, tighten the
'at bottom' threshold 80->16 so any real scroll-up detaches and only the true bottom re-sticks."""
import sys
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK    = ROOT / "docs/.bak" / "AutopilotPanel.tsx.pre130.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

EDITS = [
    ('onWheel={(e) => { if (e.deltaY < 0) atBottomRef.current = false; }} ', ''),
    ('el.scrollHeight - el.scrollTop - el.clientHeight < 80', 'el.scrollHeight - el.scrollTop - el.clientHeight < 16'),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"{CHECK} REVERTED {TARGET.name}")
        else:
            print(f"{CROSS} ABORT (nothing written): no .pre130 .bak")
        return
    src = TARGET.read_text(encoding="utf-8")
    for old, _ in EDITS:
        c = src.count(old)
        if c != 1:
            print(f"{CROSS} ABORT (nothing written): anchor count {c} != 1 for: {old[:46]}...")
            return
    if mode == "--dry-run":
        print(f"{GLASS} DRY RUN OK - 2 anchors (drop onWheel + threshold 80->16)")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    for old, new in EDITS:
        src = src.replace(old, new, 1)
    TARGET.write_text(src, encoding="utf-8")
    print(f"{CHECK} APPLIED 130 - {TARGET.name}: position-only detach, threshold 16; .bak -> {BAK.name}")

main()
