#!/usr/bin/env python3
"""Real sticky fix: th opacity was halving its bg - dim text via color not opacity; border-collapse separate; fixed-width arrow slot."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
CK = "\u2705"; CX = "\u274c"

EDITS = [
    # 1) border-collapse separate so sticky th keeps its painted bg box
    ('        .cm-table { width: 100%; border-collapse: collapse; }',
     '        .cm-table { width: 100%; border-collapse: separate; border-spacing: 0; }', 1),
    # 2) th: drop opacity (it was halving the bg); dim via color; keep solid surface bg
    ('        .cm-table th { opacity: 0.5; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; font-size: 9px; position: sticky; top: 0; z-index: 1; background: var(--surface, #0c1018); }',
     '        .cm-table th { color: var(--text3, #888); font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; font-size: 9px; position: sticky; top: 0; z-index: 2; background: var(--surface, #0c1018); border-bottom: 1px solid rgba(255,255,255,0.12); }', 1),
    # 3) th hover used opacity too -> use color
    ('        .cm-th-sort:hover { opacity: 0.85; }',
     '        .cm-th-sort:hover { color: var(--text, #ddd); }', 1),
    # 4) fixed-width arrow slot: always present, transparent when inactive (no reflow)
    ('  function useSort() {\n'
     '    const [key, setKey] = useState<SortKey>("seq");\n'
     '    const [dir, setDir] = useState(1);\n'
     '    const by = (k: SortKey) => { if (k === key) setDir((d) => -d); else { setKey(k); setDir(k === "tokens" ? -1 : 1); } };\n'
     '    const arr = (k: SortKey) => (key === k ? (dir > 0 ? " \\u25B2" : " \\u25BC") : "");',
     '  function useSort() {\n'
     '    const [key, setKey] = useState<SortKey>("seq");\n'
     '    const [dir, setDir] = useState(1);\n'
     '    const by = (k: SortKey) => { if (k === key) setDir((d) => -d); else { setKey(k); setDir(k === "tokens" ? -1 : 1); } };\n'
     '    const arr = (k: SortKey) => (\n'
     '      <span style={{ display: "inline-block", width: 10, textAlign: "center", opacity: key === k ? 1 : 0 }}>\n'
     '        {key === k && dir < 0 ? "\\u25BC" : "\\u25B2"}\n'
     '      </span>\n'
     '    );', 1),
]

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        bak = ROOT / "docs/.bak/ContextPanel.tsx.pre180.bak"
        if not bak.exists(): print(f"{CX} ABORT (nothing written): no .bak"); return
        F.write_text(bak.read_text()); print(f"{CK} REVERTED from pre180.bak"); return
    src = F.read_text()
    for old, _n, c in EDITS:
        got = src.count(old)
        if got != c: print(f"{CX} ABORT (nothing written): anchor x{got} (expected {c}): {old[:50]!r}"); return
    new = src
    for old, rep, _c in EDITS: new = new.replace(old, rep)
    if dry: print(f"{CK} DRY RUN OK - {len(EDITS)} anchors matched"); return
    bak = ROOT / "docs/.bak/ContextPanel.tsx.pre180.bak"
    bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(src); F.write_text(new)
    print(f"{CK} APPLIED ContextPanel.tsx - th opacity->color, border-collapse separate, fixed arrow slot ({len(EDITS)} edits, .bak saved)")

if __name__ == "__main__":
    main()
