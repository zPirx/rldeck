#!/usr/bin/env python3
"""158: clicking the open dots closes the menu - the doc mousedown listener fired before the button onClick and reopened it. Stop propagation on mousedown."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
TGT = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre158.bak"

# button: add onMouseDown stopPropagation so the document mousedown-close doesn't fire first
BTN_OLD = '''      <button onClick={(e) => { e.stopPropagation(); onMenuToggle?.(msg.id); }} title="turn actions"'''
BTN_NEW = '''      <button onMouseDown={(e) => e.stopPropagation()}
              onClick={(e) => { e.stopPropagation(); onMenuToggle?.(msg.id); }} title="turn actions"'''

# items: same - stop mousedown so selecting an item doesn't get pre-closed by the doc listener
ITEM_OLD = '            <div key={act} onClick={(e) => { e.stopPropagation(); onAction(msg.eventId as number, act as any); onMenuToggle?.(msg.id); }}'
ITEM_NEW = '            <div key={act} onMouseDown={(e) => e.stopPropagation()}\n                 onClick={(e) => { e.stopPropagation(); onAction(msg.eventId as number, act as any); onMenuToggle?.(msg.id); }}'

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return
    src = TGT.read_text()
    edits = [("btn", BTN_OLD, BTN_NEW), ("item", ITEM_OLD, ITEM_NEW)]
    for label, old, _ in edits:
        if src.count(old) != 1:
            print(f"ABORT (nothing written): {label} anchor matched {src.count(old)}x (want 1)"); return
    out = src
    for _, old, new in edits:
        out = out.replace(old, new)
    if DRY:
        print("DRY RUN OK (check): 2 anchors; onMouseDown stopPropagation on dots + items (doc listener no longer pre-fires)")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True); BAK.write_text(src); TGT.write_text(out)
    print("APPLIED (check): clicking open dots now closes; item-select fires cleanly")

main()
