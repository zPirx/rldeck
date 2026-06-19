#!/usr/bin/env python3
"""128: wheel-up interrupts chat autoscroll immediately; instant (non-animated) scroll
while streaming so the in-flight smooth animation can't drag the user back to bottom."""
import sys
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK    = ROOT / "docs/.bak" / "AutopilotPanel.tsx.pre128.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

EDITS = [
    ('if (atBottomRef.current) chatEndRef.current?.scrollIntoView({ behavior: "smooth" });',
     'if (atBottomRef.current) chatEndRef.current?.scrollIntoView({ behavior: streaming ? "auto" : "smooth" });'),
    ('style={{ fontSize: inferenceOpts.chat_font_size }} onScroll={',
     'style={{ fontSize: inferenceOpts.chat_font_size }} onWheel={(e) => { if (e.deltaY < 0) atBottomRef.current = false; }} onScroll={'),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"{CHECK} REVERTED {TARGET.name}")
        else:
            print(f"{CROSS} ABORT (nothing written): no .pre128 .bak")
        return
    src = TARGET.read_text(encoding="utf-8")
    for old, _ in EDITS:
        c = src.count(old)
        if c != 1:
            print(f"{CROSS} ABORT (nothing written): anchor count {c} != 1 for: {old[:48]}...")
            return
    if mode == "--dry-run":
        print(f"{GLASS} DRY RUN OK - 2 anchors matched (instant-while-streaming + onWheel interrupt)")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    for old, new in EDITS:
        src = src.replace(old, new, 1)
    TARGET.write_text(src, encoding="utf-8")
    print(f"{CHECK} APPLIED 128 - {TARGET.name}: 2 edits (wheel interrupt + instant streaming scroll); .bak -> {BAK.name}")

main()
