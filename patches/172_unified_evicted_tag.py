#!/usr/bin/env python3
"""172: extract one EvictedTag component (centered text, consistent) - replace the 2 drifting inline spans. Single design source."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre172.bak"

# shared component, inserted before ToolFrame (line 251)
COMP = '''// One EVICTED tag - centered text, used by tool frames + chat bubbles
function EvictedTag() {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", justifyContent: "center",
                   fontSize: 8, lineHeight: 1, height: 13, color: "var(--text3)",
                   border: "1px solid var(--text3)", borderRadius: 3, padding: "0 4px",
                   letterSpacing: 0.5, flex: "0 0 auto", boxSizing: "border-box" }}>EVICTED</span>
  );
}
function ToolFrame({ frame, onToggle, evicted }: { frame: ToolCallFrame; onToggle: () => void; evicted?: boolean }) {'''
COMP_ANCHOR = 'function ToolFrame({ frame, onToggle, evicted }: { frame: ToolCallFrame; onToggle: () => void; evicted?: boolean }) {'

# replace tool-header instance
TOOL_OLD = '''        {evicted && <span style={{ fontSize: 8, color: "var(--text3)", border: "1px solid var(--text3)",
                                   borderRadius: 3, padding: "0 4px", marginLeft: 4, letterSpacing: 0.5 }}>EVICTED</span>}'''
TOOL_NEW = '''        {evicted && <span style={{ marginLeft: 4 }}><EvictedTag /></span>}'''

# replace bubble instance
BUB_OLD = '''        {msg.state === "evicted" && <span style={{ fontSize: 8, color: "var(--text3)", border: "1px solid var(--text3)", borderRadius: 3, padding: "0 4px", letterSpacing: 0.5, flex: "0 0 auto" }}>EVICTED</span>}'''
BUB_NEW = '''        {msg.state === "evicted" && <EvictedTag />}'''

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        PANEL.write_text(BAK.read_text()); print("REVERTED"); return
    src = PANEL.read_text()
    for label, a in [("comp-anchor", COMP_ANCHOR), ("tool", TOOL_OLD), ("bub", BUB_OLD)]:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return
    out = src.replace(COMP_ANCHOR, COMP).replace(TOOL_OLD, TOOL_NEW).replace(BUB_OLD, BUB_NEW)
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 3 anchors 1x; EvictedTag component + 2 call sites unified (centered text)")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); PANEL.write_text(out)
    print("APPLIED OK: single EvictedTag component, both bubbles unified")

main()
