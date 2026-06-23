#!/usr/bin/env python3
"""Pinned grey Meta header (subset of Chat); make the Chat state column sortable."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
CK = "\u2705"; CX = "\u274c"

EDITS = [
    # 1) sort key type + helpers: add "state"
    ('const [sortKey, setSortKey] = useState<"seq" | "tokens">("seq");',
     'const [sortKey, setSortKey] = useState<"seq" | "tokens" | "state">("seq");', 1),
    ('  const sortBy = (k: "seq" | "tokens") => {',
     '  const sortBy = (k: "seq" | "tokens" | "state") => {', 1),
    ('  const arrow = (k: "seq" | "tokens") => (sortKey === k ? (sortDir > 0 ? " \\u25B2" : " \\u25BC") : "");',
     '  const arrow = (k: "seq" | "tokens" | "state") => (sortKey === k ? (sortDir > 0 ? " \\u25B2" : " \\u25BC") : "");', 1),
    # 2) comparator: handle state (string compare)
    ('    const av = sortKey === "tokens" ? (a.token_count || 0) : a.seq;\n'
     '    const bv = sortKey === "tokens" ? (b.token_count || 0) : b.seq;',
     '    const av = sortKey === "tokens" ? (a.token_count || 0) : sortKey === "state" ? a.state : a.seq;\n'
     '    const bv = sortKey === "tokens" ? (b.token_count || 0) : sortKey === "state" ? b.state : b.seq;', 1),
    # 3) Pinned Section gets grey Meta header (sum of pinned token_count, subset of Chat)
    ('      <Section title="Pinned" defaultOpen={pinnedRows.length > 0} count={`${pinnedRows.length} pinned`}>',
     '      <Section title="Pinned" defaultOpen={pinnedRows.length > 0} count={`${pinnedRows.length} pinned`}\n'
     '        meta={pinnedRows.length ? <Meta grey tokens={pinnedRows.reduce((a, it) => a + (it.token_count || 0), 0)} sub="counted within Chat" /> : undefined}>', 1),
    # 4) state column header -> sortable
    ('              <th>role</th><th>state</th><th>flags</th><th>preview</th>',
     '              <th>role</th><th className="cm-th-sort" onClick={() => sortBy("state")}>state{arrow("state")}</th><th>flags</th><th>preview</th>', 1),
]

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        bak = ROOT / "docs/.bak/ContextPanel.tsx.pre176.bak"
        if not bak.exists(): print(f"{CX} ABORT (nothing written): no .bak"); return
        F.write_text(bak.read_text()); print(f"{CK} REVERTED from pre176.bak"); return
    src = F.read_text()
    for old, _n, c in EDITS:
        got = src.count(old)
        if got != c: print(f"{CX} ABORT (nothing written): anchor x{got} (expected {c}): {old[:55]!r}"); return
    new = src
    for old, rep, _c in EDITS: new = new.replace(old, rep)
    if dry: print(f"{CK} DRY RUN OK - {len(EDITS)} anchors matched"); return
    bak = ROOT / "docs/.bak/ContextPanel.tsx.pre176.bak"
    bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(src); F.write_text(new)
    print(f"{CK} APPLIED ContextPanel.tsx - pinned grey Meta + state sortable ({len(EDITS)} edits, .bak saved)")

if __name__ == "__main__":
    main()
