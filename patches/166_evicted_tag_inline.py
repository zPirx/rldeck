#!/usr/bin/env python3
"""166: EVICTED tag inline with the kind content (was stacked above) via inline-flex row; dots stay top:4 right:6."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre166.bak"

# wrap tag+content in a flex row when evicted; tag gets verticalAlign baseline via flex align-center
OLD = '''      <div className={cn("ap-msg-bubble", isUser && "ap-msg-bubble--user")} style={{ opacity: msg.state === "evicted" ? 0.5 : 1 }}>
        {msg.state === "evicted" && <span style={{ fontSize: 8, color: "var(--text3)", border: "1px solid var(--text3)", borderRadius: 3, padding: "0 4px", marginRight: 4, letterSpacing: 0.5 }}>EVICTED</span>}
        {thinkingText && ('''
NEW = '''      <div className={cn("ap-msg-bubble", isUser && "ap-msg-bubble--user")}
           style={{ opacity: msg.state === "evicted" ? 0.5 : 1,
                    display: msg.state === "evicted" ? "flex" : undefined,
                    alignItems: msg.state === "evicted" ? "center" : undefined,
                    gap: msg.state === "evicted" ? 6 : undefined }}>
        {msg.state === "evicted" && <span style={{ fontSize: 8, color: "var(--text3)", border: "1px solid var(--text3)", borderRadius: 3, padding: "0 4px", letterSpacing: 0.5, flex: "0 0 auto" }}>EVICTED</span>}
        {thinkingText && ('''

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        PANEL.write_text(BAK.read_text()); print("REVERTED"); return
    src = PANEL.read_text()
    if src.count(OLD) != 1:
        print(f"ABORT (nothing written): anchor matched {src.count(OLD)}x (want 1)"); return
    out = src.replace(OLD, NEW)
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 1 anchor; evicted bubble -> flex row, tag inline with kind")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); PANEL.write_text(out)
    print("APPLIED OK: EVICTED tag inline with content")

main()
