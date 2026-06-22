#!/usr/bin/env python3
"""170: tool row arrow-above-frame bug - .ap-msg--tool CSS sets flex-direction:column (l918); override to row inline so arrow sits IN FRONT."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre170.bak"

OLD = '''           style={{ position: "relative", paddingRight: 26, width: "100%",
                    display: "flex", alignItems: "flex-start", gap: 4,
                    zIndex: menuOpen ? 30 : "auto" }}>'''
NEW = '''           style={{ position: "relative", paddingRight: 26, width: "100%",
                    display: "flex", flexDirection: "row", alignItems: "flex-start", gap: 4,
                    zIndex: menuOpen ? 30 : "auto" }}>'''

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        PANEL.write_text(BAK.read_text()); print("REVERTED"); return
    src = PANEL.read_text()
    if src.count(OLD) != 1:
        print(f"ABORT (nothing written): anchor matched {src.count(OLD)}x (want 1)"); return
    out = src.replace(OLD, NEW)
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 1 anchor; flexDirection:row overrides .ap-msg--tool column")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); PANEL.write_text(out)
    print("APPLIED OK: tool arrow now in front of the frame")

main()
