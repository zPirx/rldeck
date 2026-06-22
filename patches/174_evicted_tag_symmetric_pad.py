#!/usr/bin/env python3
"""174: EvictedTag - drop fixed height (caused 1px-high in tool header); symmetric vertical padding + inline-flex centers identically in any parent. Also drop the tool-header marginLeft wrapper, use gap."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre174.bak"

# component: remove fixed height:13, use symmetric padding so text is truly centered
COMP_OLD = '''    <span style={{ display: "inline-flex", alignItems: "center", justifyContent: "center",
                   fontSize: 8, lineHeight: 1, height: 13, color: "var(--text3)",
                   border: "1px solid var(--text3)", borderRadius: 3, padding: "0 4px",
                   letterSpacing: 0.5, flex: "0 0 auto", boxSizing: "border-box" }}>EVICTED</span>'''
COMP_NEW = '''    <span style={{ display: "inline-flex", alignItems: "center", justifyContent: "center",
                   fontSize: 8, lineHeight: 1, color: "var(--text3)",
                   border: "1px solid var(--text3)", borderRadius: 3, padding: "2px 4px",
                   letterSpacing: 0.5, flex: "0 0 auto", boxSizing: "border-box", verticalAlign: "middle" }}>EVICTED</span>'''

# tool header: drop the marginLeft wrapper span; header is flex w/ gap:5 already
TOOL_OLD = '        {evicted && <span style={{ marginLeft: 4 }}><EvictedTag /></span>}'
TOOL_NEW = '        {evicted && <EvictedTag />}'

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        PANEL.write_text(BAK.read_text()); print("REVERTED"); return
    src = PANEL.read_text()
    for label, a in [("comp", COMP_OLD), ("tool", TOOL_OLD)]:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return
    out = src.replace(COMP_OLD, COMP_NEW).replace(TOOL_OLD, TOOL_NEW)
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 2 anchors 1x; tag symmetric pad (no fixed height), tool wrapper dropped -> header gap handles spacing")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); PANEL.write_text(out)
    print("APPLIED OK: EvictedTag truly centered + identical in all parents")

main()
