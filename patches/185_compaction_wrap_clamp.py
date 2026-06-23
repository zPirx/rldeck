#!/usr/bin/env python3
"""Clamp shared cm-table to panel width (table-layout fixed); wrap the detail/foldturn prose cell (override nowrap)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
CK = "\u2705"; CX = "\u274c"

EDITS = [
    # 1) clamp the shared table to the container; fixed layout so columns honor 100%
    ('        .cm-table { width: 100%; border-collapse: separate; border-spacing: 0; }',
     '        .cm-table { width: 100%; max-width: 100%; table-layout: fixed; border-collapse: separate; border-spacing: 0; }', 1),
    # 2) wrapping prose cell class (overrides the blanket nowrap on td) + wrap foldturn content
    ('        .cm-foldturn { margin: 3px 0 3px 8px; padding-left: 8px; border-left: 2px solid rgba(255,255,255,0.12); opacity: 0.8; font-size: 10px; }',
     '        .cm-detail-cell { white-space: normal; }\n'
     '        .cm-foldturn { margin: 3px 0 3px 8px; padding-left: 8px; border-left: 2px solid rgba(255,255,255,0.12); opacity: 0.8; font-size: 10px; white-space: pre-wrap; word-break: break-word; overflow-wrap: anywhere; }', 1),
    # 3) detail cm-detail wraps + breaks long tokens
    ('        .cm-detail { white-space: pre-wrap; font-size: 11px; line-height: 1.5; opacity: 0.85; padding: 6px 8px; background: rgba(255,255,255,0.03); border-radius: 6px; }',
     '        .cm-detail { white-space: pre-wrap; word-break: break-word; overflow-wrap: anywhere; font-size: 11px; line-height: 1.5; opacity: 0.85; padding: 6px 8px; background: rgba(255,255,255,0.03); border-radius: 6px; }', 1),
    # 4) mark the expanded detail <td> as the wrapping cell
    ('                    <tr><td colSpan={4}>\n'
     '                      <div className="cm-detail" style={{ width: "100%", boxSizing: "border-box" }}>{s.preview || "(no summary preview)"}</div>',
     '                    <tr><td colSpan={4} className="cm-detail-cell">\n'
     '                      <div className="cm-detail" style={{ width: "100%", boxSizing: "border-box" }}>{s.preview || "(no summary preview)"}</div>', 1),
]

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        bak = ROOT / "docs/.bak/ContextPanel.tsx.pre185.bak"
        if not bak.exists(): print(f"{CX} ABORT (nothing written): no .bak"); return
        F.write_text(bak.read_text()); print(f"{CK} REVERTED from pre185.bak"); return
    src = F.read_text()
    for old, _n, c in EDITS:
        got = src.count(old)
        if got != c: print(f"{CX} ABORT (nothing written): anchor x{got} (expected {c}): {old[:48]!r}"); return
    new = src
    for old, rep, _c in EDITS: new = new.replace(old, rep)
    if dry: print(f"{CK} DRY RUN OK - {len(EDITS)} anchors matched"); return
    bak = ROOT / "docs/.bak/ContextPanel.tsx.pre185.bak"
    bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(src); F.write_text(new)
    print(f"{CK} APPLIED ContextPanel.tsx - table clamp + wrapping detail/foldturn ({len(EDITS)} edits, .bak saved)")

if __name__ == "__main__":
    main()
