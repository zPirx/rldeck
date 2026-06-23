#!/usr/bin/env python3
"""Sticky th flush+opaque (surface bg, no top gap); independent sort state per table via useSort."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
CK = "\u2705"; CX = "\u274c"

EDITS = [
    # 1) th bg -> real surface; flush at top
    ('position: sticky; top: 0; z-index: 1; background: var(--bg2, #1e1e22); }',
     'position: sticky; top: 0; z-index: 1; background: var(--surface, #0c1018); }', 1),
    # 2) kill the top padding gap; keep horizontal padding on the row only
    ('        .cm-scroll { overflow: auto; padding: 8px 10px; }',
     '        .cm-scroll { overflow: auto; padding: 0 10px; }', 1),
    # 3) replace shared sort state + helpers with a reusable useSort hook (one comparator, two states)
    ('  const [sortKey, setSortKey] = useState<"seq" | "tokens" | "state">("seq");\n'
     '  const [sortDir, setSortDir] = useState(1);',
     '  type SortKey = "seq" | "tokens" | "state";\n'
     '  function useSort() {\n'
     '    const [key, setKey] = useState<SortKey>("seq");\n'
     '    const [dir, setDir] = useState(1);\n'
     '    const by = (k: SortKey) => { if (k === key) setDir((d) => -d); else { setKey(k); setDir(k === "tokens" ? -1 : 1); } };\n'
     '    const arr = (k: SortKey) => (key === k ? (dir > 0 ? " \\u25B2" : " \\u25BC") : "");\n'
     '    const cmp = (a: Manifest, b: Manifest) => {\n'
     '      const av = key === "tokens" ? (a.token_count || 0) : key === "state" ? a.state : a.seq;\n'
     '      const bv = key === "tokens" ? (b.token_count || 0) : key === "state" ? b.state : b.seq;\n'
     '      const c = typeof av === "string" ? av.localeCompare(bv as string) : (av as number) - (bv as number);\n'
     '      return c * dir;\n'
     '    };\n'
     '    return { by, arr, cmp };\n'
     '  }\n'
     '  const chatSort = useSort();\n'
     '  const pinSort = useSort();', 1),
    # 4) remove the now-dead standalone sortBy/arrow/cmp/sortedItems/sortedPinned block
    ('  const sortBy = (k: "seq" | "tokens" | "state") => {\n'
     '    if (k === sortKey) setSortDir((d) => -d);\n'
     '    else { setSortKey(k); setSortDir(k === "tokens" ? -1 : 1); }\n'
     '  };\n'
     '  const arrow = (k: "seq" | "tokens" | "state") => (sortKey === k ? (sortDir > 0 ? " \\u25B2" : " \\u25BC") : "");\n'
     '  const cmp = (a: Manifest, b: Manifest) => {\n'
     '    const av = sortKey === "tokens" ? (a.token_count || 0) : sortKey === "state" ? a.state : a.seq;\n'
     '    const bv = sortKey === "tokens" ? (b.token_count || 0) : sortKey === "state" ? b.state : b.seq;\n'
     '    const c = typeof av === "string" ? av.localeCompare(bv as string) : (av as number) - (bv as number);\n'
     '    return c * sortDir;\n'
     '  };\n'
     '  const sortedItems = [...items].sort(cmp);\n'
     '  const sortedPinned = [...pinnedRows].sort(cmp);',
     '  const sortedItems = [...items].sort(chatSort.cmp);\n'
     '  const sortedPinned = [...pinnedRows].sort(pinSort.cmp);', 1),
    # 5) Pinned headers -> pinSort
    ('              <th className="cm-th-sort" onClick={() => sortBy("seq")}>seq{arrow("seq")}</th>\n'
     '              <th>role</th>\n'
     '              <th className="cm-th-sort" onClick={() => sortBy("state")}>state{arrow("state")}</th>\n'
     '              <th>preview</th>\n'
     '              <th className="cm-th-sort cm-num" onClick={() => sortBy("tokens")}>tokens{arrow("tokens")}</th>',
     '              <th className="cm-th-sort" onClick={() => pinSort.by("seq")}>seq{pinSort.arr("seq")}</th>\n'
     '              <th>role</th>\n'
     '              <th className="cm-th-sort" onClick={() => pinSort.by("state")}>state{pinSort.arr("state")}</th>\n'
     '              <th>preview</th>\n'
     '              <th className="cm-th-sort cm-num" onClick={() => pinSort.by("tokens")}>tokens{pinSort.arr("tokens")}</th>', 1),
    # 6) Chat headers -> chatSort
    ('              <th className="cm-th-sort" onClick={() => sortBy("seq")}>seq{arrow("seq")}</th>\n'
     '              <th>role</th><th className="cm-th-sort" onClick={() => sortBy("state")}>state{arrow("state")}</th><th>flags</th><th>preview</th>\n'
     '              <th className="cm-th-sort cm-num" onClick={() => sortBy("tokens")}>tokens{arrow("tokens")}</th>',
     '              <th className="cm-th-sort" onClick={() => chatSort.by("seq")}>seq{chatSort.arr("seq")}</th>\n'
     '              <th>role</th><th className="cm-th-sort" onClick={() => chatSort.by("state")}>state{chatSort.arr("state")}</th><th>flags</th><th>preview</th>\n'
     '              <th className="cm-th-sort cm-num" onClick={() => chatSort.by("tokens")}>tokens{chatSort.arr("tokens")}</th>', 1),
]

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        bak = ROOT / "docs/.bak/ContextPanel.tsx.pre179.bak"
        if not bak.exists(): print(f"{CX} ABORT (nothing written): no .bak"); return
        F.write_text(bak.read_text()); print(f"{CK} REVERTED from pre179.bak"); return
    src = F.read_text()
    for old, _n, c in EDITS:
        got = src.count(old)
        if got != c: print(f"{CX} ABORT (nothing written): anchor x{got} (expected {c}): {old[:50]!r}"); return
    new = src
    for old, rep, _c in EDITS: new = new.replace(old, rep)
    if dry: print(f"{CK} DRY RUN OK - {len(EDITS)} anchors matched"); return
    bak = ROOT / "docs/.bak/ContextPanel.tsx.pre179.bak"
    bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(src); F.write_text(new)
    print(f"{CK} APPLIED ContextPanel.tsx - sticky flush+opaque + independent chat/pin sort ({len(EDITS)} edits, .bak saved)")

if __name__ == "__main__":
    main()
