#!/usr/bin/env python3
"""169: tool frame wrapper fills row width (minWidth:0 + width:100%); arrow aligned to the ~26px header center."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre169.bak"

# wrapper: flex:1 -> grow + minWidth:0 + width 100% so the frame fills the row
WRAP_OLD = '        <div style={{ opacity: msg.state === "evicted" ? 0.5 : 1, flex: 1 }}>'
WRAP_NEW = '        <div style={{ opacity: msg.state === "evicted" ? 0.5 : 1, flex: "1 1 0%", minWidth: 0, width: "100%" }}>'

# arrow: align to header center (header min-height 26px) - bump margin-top
ARROW_OLD = '        <span className="ap-msg-prefix" style={{ color: "#f59e0b" }}>{"<"}</span>'
ARROW_NEW = '        <span className="ap-msg-prefix" style={{ color: "#f59e0b", marginTop: 7 }}>{"<"}</span>'

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        PANEL.write_text(BAK.read_text()); print("REVERTED"); return
    src = PANEL.read_text()
    for label, a in [("wrap", WRAP_OLD), ("arrow", ARROW_OLD)]:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return
    out = src.replace(WRAP_OLD, WRAP_NEW).replace(ARROW_OLD, ARROW_NEW)
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 2 anchors 1x; wrapper grows (minWidth:0,width:100%), arrow marginTop 7 to header center")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); PANEL.write_text(out)
    print("APPLIED OK: tool frame fills width, arrow aligned to header")

main()
