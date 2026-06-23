#!/usr/bin/env python3
"""Solid sticky-th bg; Pinned table sortable (shares sortBy/arrow, sorts pinnedRows)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
CK = "\u2705"; CX = "\u274c"

EDITS = [
    # 1) sticky th: solid theme bg instead of the mismatched literal
    ('position: sticky; top: 0; z-index: 1; background: #1b1b1f; }',
     'position: sticky; top: 0; z-index: 1; background: var(--bg2, #1e1e22); }', 1),
    # 2) derive a sorted pinned list from the same sort keys (after sortedItems)
    ('  const sortedItems = [...items].sort((a, b) => {\n'
     '    const av = sortKey === "tokens" ? (a.token_count || 0) : sortKey === "state" ? a.state : a.seq;\n'
     '    const bv = sortKey === "tokens" ? (b.token_count || 0) : sortKey === "state" ? b.state : b.seq;\n'
     '    const c = typeof av === "string" ? av.localeCompare(bv as string) : (av as number) - (bv as number);\n'
     '    return c * sortDir;\n'
     '  });',
     '  const cmp = (a: Manifest, b: Manifest) => {\n'
     '    const av = sortKey === "tokens" ? (a.token_count || 0) : sortKey === "state" ? a.state : a.seq;\n'
     '    const bv = sortKey === "tokens" ? (b.token_count || 0) : sortKey === "state" ? b.state : b.seq;\n'
     '    const c = typeof av === "string" ? av.localeCompare(bv as string) : (av as number) - (bv as number);\n'
     '    return c * sortDir;\n'
     '  };\n'
     '  const sortedItems = [...items].sort(cmp);\n'
     '  const sortedPinned = [...pinnedRows].sort(cmp);', 1),
    # 3) Pinned thead -> sortable (seq/role/state/tokens); drop the dead empty <th>
    ('            <thead><tr><th>seq</th><th>role</th><th>preview</th><th className="cm-num">tokens</th><th></th></tr></thead>',
     '            <thead><tr>\n'
     '              <th className="cm-th-sort" onClick={() => sortBy("seq")}>seq{arrow("seq")}</th>\n'
     '              <th>role</th>\n'
     '              <th className="cm-th-sort" onClick={() => sortBy("state")}>state{arrow("state")}</th>\n'
     '              <th>preview</th>\n'
     '              <th className="cm-th-sort cm-num" onClick={() => sortBy("tokens")}>tokens{arrow("tokens")}</th>\n'
     '              <th></th>\n'
     '            </tr></thead>', 1),
    # 4) Pinned tbody maps sortedPinned (was pinnedRows) + show state cell
    ('              {pinnedRows.map((it) => (\n'
     '                <tr key={`pin-${it.event_id}`} className="cm-row" title={`id: ${it.event_id}`}>\n'
     '                  <td>{it.seq}</td>\n'
     '                  <td>{it.role}</td>\n'
     '                  <td className="cm-prev" title={it.preview}>{it.preview}</td>',
     '              {sortedPinned.map((it) => (\n'
     '                <tr key={`pin-${it.event_id}`} className="cm-row" title={`id: ${it.event_id}`}>\n'
     '                  <td>{it.seq}</td>\n'
     '                  <td>{it.role}</td>\n'
     '                  <td><span className="cm-dot" style={{ background: STATE_COLOR[it.state] || "#888" }} />{it.state}</td>\n'
     '                  <td className="cm-prev" title={it.preview}>{it.preview}</td>', 1),
]

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        bak = ROOT / "docs/.bak/ContextPanel.tsx.pre178.bak"
        if not bak.exists(): print(f"{CX} ABORT (nothing written): no .bak"); return
        F.write_text(bak.read_text()); print(f"{CK} REVERTED from pre178.bak"); return
    src = F.read_text()
    for old, _n, c in EDITS:
        got = src.count(old)
        if got != c: print(f"{CX} ABORT (nothing written): anchor x{got} (expected {c}): {old[:55]!r}"); return
    new = src
    for old, rep, _c in EDITS: new = new.replace(old, rep)
    if dry: print(f"{CK} DRY RUN OK - {len(EDITS)} anchors matched"); return
    bak = ROOT / "docs/.bak/ContextPanel.tsx.pre178.bak"
    bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(src); F.write_text(new)
    print(f"{CK} APPLIED ContextPanel.tsx - sticky bg + pinned sortable + state cell ({len(EDITS)} edits, .bak saved)")

if __name__ == "__main__":
    main()
