#!/usr/bin/env python3
"""154: kebab dots -> absolute top-right (both roles), nudged down, brighter; dropdown opens inward (no left clip)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
TGT = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre154.bak"

# span: float -> absolute top-right of the bubble (bubble div needs position; the ap-msg has it via layout,
# but to be safe we anchor the span to the bubble's right edge with absolute + right offset)
SPAN_OLD = '    <span style={{ position: "relative", float: "right", marginLeft: 6 }}>'
SPAN_NEW = '    <span style={{ position: "absolute", top: 4, right: 6, zIndex: 21 }}>'

# button: brighter (0.5 -> 0.75, color --text2)
BTN_OLD = '''      <button onClick={() => setMenuOpen(o => !o)} title="turn actions"
              style={{ background: "none", border: "none", color: "var(--text3)", cursor: "pointer",
                       fontSize: 13, lineHeight: 1, padding: "0 2px", opacity: msg.pinned ? 1 : 0.5 }}>'''
BTN_NEW = '''      <button onClick={() => setMenuOpen(o => !o)} title="turn actions"
              style={{ background: "none", border: "none", color: "var(--text2)", cursor: "pointer",
                       fontSize: 13, lineHeight: 1, padding: "0 2px", opacity: msg.pinned ? 1 : 0.75 }}>'''

# dropdown: open inward/leftward so it never clips the bubble's left edge
DD_OLD = '        <div style={{ position: "absolute", right: 0, top: 18, zIndex: 20, background: "var(--bg2)",'
DD_NEW = '        <div style={{ position: "absolute", right: 0, top: 20, zIndex: 22, background: "var(--bg2)",'

# the bubble container must be position:relative for absolute span to anchor to IT (not the panel)
RET_OLD = '    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")}>\n      {kebab}'
RET_NEW = '    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative" }}>\n      {kebab}'

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return
    src = TGT.read_text()
    edits = [("span", SPAN_OLD, SPAN_NEW), ("btn", BTN_OLD, BTN_NEW),
             ("dropdown", DD_OLD, DD_NEW), ("relative", RET_OLD, RET_NEW)]
    for label, old, _ in edits:
        if src.count(old) != 1:
            print(f"ABORT (nothing written): {label} anchor matched {src.count(old)}x (want 1)"); return
    out = src
    for _, old, new in edits:
        out = out.replace(old, new)
    if DRY:
        print("DRY RUN OK (check): 4 anchors 1x; dots -> absolute top-right both roles, brighter, bubble relative-positioned")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True); BAK.write_text(src); TGT.write_text(out)
    print("APPLIED (check): kebab repositioned (absolute top-right, brighter, +relative bubble)")

main()
