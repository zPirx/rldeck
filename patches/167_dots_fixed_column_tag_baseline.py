#!/usr/bin/env python3
"""167: dots in a fixed right column (rows full-width, kebab right:8 uniform) - robust to bubble width; EVICTED tag on text baseline."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre167.bak"

# kebab span: uniform right offset (8), aligns across all rows
SPAN_OLD = '    <span style={{ position: "absolute", top: 4, right: 6, zIndex: 21 }}>'
SPAN_NEW = '    <span style={{ position: "absolute", top: 6, right: 8, zIndex: 21 }}>'

# tool row: full width so right:8 lands at the same X as chat rows
TOOL_OLD = '''      <div ref={toolRef} className="ap-msg ap-msg--tool"
           style={{ position: "relative", paddingRight: 22, maxWidth: "97%",
                    zIndex: menuOpen ? 30 : "auto" }}>'''
TOOL_NEW = '''      <div ref={toolRef} className="ap-msg ap-msg--tool"
           style={{ position: "relative", paddingRight: 26, width: "100%",
                    zIndex: menuOpen ? 30 : "auto" }}>'''

# default (user/assistant) row: full width
DEF_OLD = '    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative", paddingRight: 22, zIndex: menuOpen ? 30 : "auto" }}>'
DEF_NEW = '    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative", paddingRight: 26, width: "100%", zIndex: menuOpen ? 30 : "auto" }}>'

# tag baseline: flex row alignItems baseline (was center)
TAG_OLD = '''           style={{ opacity: msg.state === "evicted" ? 0.5 : 1,
                    display: msg.state === "evicted" ? "flex" : undefined,
                    alignItems: msg.state === "evicted" ? "center" : undefined,
                    gap: msg.state === "evicted" ? 6 : undefined }}>'''
TAG_NEW = '''           style={{ opacity: msg.state === "evicted" ? 0.5 : 1,
                    display: msg.state === "evicted" ? "flex" : undefined,
                    alignItems: msg.state === "evicted" ? "baseline" : undefined,
                    gap: msg.state === "evicted" ? 6 : undefined }}>'''

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        PANEL.write_text(BAK.read_text()); print("REVERTED"); return
    src = PANEL.read_text()
    checks = [("span", SPAN_OLD), ("tool", TOOL_OLD), ("def", DEF_OLD), ("tag", TAG_OLD)]
    for label, a in checks:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return
    out = src.replace(SPAN_OLD, SPAN_NEW).replace(TOOL_OLD, TOOL_NEW).replace(DEF_OLD, DEF_NEW).replace(TAG_OLD, TAG_NEW)
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 4 anchors 1x; rows full-width + kebab right:8 (fixed column), tag baseline")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); PANEL.write_text(out)
    print("APPLIED OK: dots in a fixed right column, tag on text baseline")

main()
