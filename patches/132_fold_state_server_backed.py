#!/usr/bin/env python3
"""132: persist Context-panel section open/closed state server-side (usePersistentState
-> /api/settings) instead of localStorage, which the environment wipes on app exit -
the 'always unfolded on fresh start' bug. Resize stays on localStorage (separate)."""
import sys
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
BAK    = ROOT / "docs/.bak" / "ContextPanel.tsx.pre132.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

EDITS = [
    ('import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";',
     'import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";\n'
     'import { usePersistentState } from "../../hooks/usePersistentState";'),
    ('''  const _k = `cm_sec_open_${title}`;
  const [open, setOpen] = useState(() => { const v = localStorage.getItem(_k); return v === null ? !!defaultOpen : v === "1"; });''',
     '''  const [open, setOpen] = usePersistentState(`rldeck_cm_open_${title}`, !!defaultOpen);'''),
    ('''      <div className="cm-sec-head" onClick={() => setOpen((o) => { const n = !o; localStorage.setItem(_k, n ? "1" : "0"); return n; })}>''',
     '''      <div className="cm-sec-head" onClick={() => setOpen((o) => !o)}>'''),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"{CHECK} REVERTED {TARGET.name}")
        else:
            print(f"{CROSS} ABORT (nothing written): no .pre132 .bak")
        return
    src = TARGET.read_text(encoding="utf-8")
    for old, _ in EDITS:
        c = src.count(old)
        if c != 1:
            print(f"{CROSS} ABORT (nothing written): anchor count {c} != 1 for: {old.splitlines()[0][:46]}...")
            return
    if mode == "--dry-run":
        print(f"{GLASS} DRY RUN OK - 3 anchors (import + section open-state -> server-backed)")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    for old, new in EDITS:
        src = src.replace(old, new, 1)
    TARGET.write_text(src, encoding="utf-8")
    print(f"{CHECK} APPLIED 132 - {TARGET.name}: section open-state now server-persisted; .bak -> {BAK.name}")

main()
