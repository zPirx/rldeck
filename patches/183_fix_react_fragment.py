#!/usr/bin/env python3
"""Hotfix: React.Fragment crash (no React namespace import) -> named Fragment."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
CK = "\u2705"; CX = "\u274c"

EDITS = [
    ('import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";',
     'import { Fragment, useCallback, useEffect, useRef, useState, type ReactNode } from "react";', 1),
    ('                <React.Fragment key={s.event_id}>', '                <Fragment key={s.event_id}>', 1),
    ('                </React.Fragment>', '                </Fragment>', 1),
]

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        bak = ROOT / "docs/.bak/ContextPanel.tsx.pre183.bak"
        if not bak.exists(): print(f"{CX} ABORT (nothing written): no .bak"); return
        F.write_text(bak.read_text()); print(f"{CK} REVERTED from pre183.bak"); return
    src = F.read_text()
    for old, _n, c in EDITS:
        got = src.count(old)
        if got != c: print(f"{CX} ABORT (nothing written): anchor x{got} (expected {c}): {old[:50]!r}"); return
    new = src
    for old, rep, _c in EDITS: new = new.replace(old, rep)
    if dry: print(f"{CK} DRY RUN OK - {len(EDITS)} anchors matched"); return
    bak = ROOT / "docs/.bak/ContextPanel.tsx.pre183.bak"
    bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(src); F.write_text(new)
    print(f"{CK} APPLIED ContextPanel.tsx - React.Fragment -> named Fragment (3 edits, .bak saved)")

if __name__ == "__main__":
    main()
