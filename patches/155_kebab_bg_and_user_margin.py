#!/usr/bin/env python3
"""155: kebab dropdown opaque bg (was transparent/--bg2); user bubble gains right padding so text clears the dots."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
TGT = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre155.bak"

# 1) dropdown: opaque solid background (literal hex, no inherited alpha) + keep border
DD_OLD = '        <div style={{ position: "absolute", right: 0, top: 20, zIndex: 22, background: "var(--bg2)",\n                      border: "1px solid var(--border)", borderRadius: 4, fontSize: 11, minWidth: 110,\n                      boxShadow: "0 2px 8px rgba(0,0,0,0.4)" }}>'
DD_NEW = '        <div style={{ position: "absolute", right: 0, top: 20, zIndex: 22, background: "#23272f",\n                      border: "1px solid #3a3f4b", borderRadius: 4, fontSize: 11, minWidth: 110,\n                      boxShadow: "0 4px 14px rgba(0,0,0,0.6)" }}>'

# 2) menu item hover bg also needs an opaque value (--bg3 may be transparent too)
HV_OLD = '''                 onMouseEnter={e => (e.currentTarget.style.background = "var(--bg3)")}
                 onMouseLeave={e => (e.currentTarget.style.background = "transparent")}>'''
HV_NEW = '''                 onMouseEnter={e => (e.currentTarget.style.background = "#313742")}
                 onMouseLeave={e => (e.currentTarget.style.background = "transparent")}>'''

# 3) user bubble: right padding so content clears the top-right dots (the bubble div is now relative)
RET_OLD = '    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative" }}>'
RET_NEW = '    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative", paddingRight: 22 }}>'

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return
    src = TGT.read_text()
    edits = [("dropdown", DD_OLD, DD_NEW), ("hover", HV_OLD, HV_NEW), ("padding", RET_OLD, RET_NEW)]
    for label, old, _ in edits:
        if src.count(old) != 1:
            print(f"ABORT (nothing written): {label} anchor matched {src.count(old)}x (want 1)"); return
    out = src
    for _, old, new in edits:
        out = out.replace(old, new)
    if DRY:
        print("DRY RUN OK (check): 3 anchors 1x; opaque dropdown bg #23272f, opaque hover, user bubble paddingRight 22")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True); BAK.write_text(src); TGT.write_text(out)
    print("APPLIED (check): kebab dropdown opaque + user bubble clears the dots")

main()
