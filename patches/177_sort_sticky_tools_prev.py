#!/usr/bin/env python3
"""Fix string-sort (state), sticky table headers, grey Tools header line, preview fills width."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
CK = "\u2705"; CX = "\u274c"

EDITS = [
    # 1) comparator: string-safe compare (state) instead of numeric subtraction
    ('    const av = sortKey === "tokens" ? (a.token_count || 0) : sortKey === "state" ? a.state : a.seq;\n'
     '    const bv = sortKey === "tokens" ? (b.token_count || 0) : sortKey === "state" ? b.state : b.seq;\n'
     '    return (av - bv) * sortDir;',
     '    const av = sortKey === "tokens" ? (a.token_count || 0) : sortKey === "state" ? a.state : a.seq;\n'
     '    const bv = sortKey === "tokens" ? (b.token_count || 0) : sortKey === "state" ? b.state : b.seq;\n'
     '    const c = typeof av === "string" ? av.localeCompare(bv as string) : (av as number) - (bv as number);\n'
     '    return c * sortDir;', 1),
    # 2) sticky headers: th sticks to top of cm-scroll, opaque bg so rows pass under
    ('        .cm-table th { opacity: 0.5; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; font-size: 9px; }',
     '        .cm-table th { opacity: 0.5; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; font-size: 9px; '
     'position: sticky; top: 0; z-index: 1; background: #1b1b1f; }', 1),
    # 3) preview fills remaining width (drop the hard max so it doesn't crowd/overlap)
    ('        .cm-prev { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 420px; opacity: 0.8; }',
     '        .cm-prev { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 0; width: 100%; opacity: 0.8; }', 1),
    # 4) grey Tools header line so total reconciles (sys + chat + tools = total)
    ('      <Section title="Files" count="empty" dim>',
     '      <Section title="Tool schemas" count="every-call overhead" dim\n'
     '        meta={tk && tk.tools ? <Meta grey tokens={tk.tools} pct={pct(tk.tools)} /> : undefined}>\n'
     '        <div className="cm-pending">The {fmt(tk?.tools || 0)} tokens of tool definitions sent on every request (not a chat turn). Counts toward the header total.</div>\n'
     '      </Section>\n\n'
     '      <Section title="Files" count="empty" dim>', 1),
]

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        bak = ROOT / "docs/.bak/ContextPanel.tsx.pre177.bak"
        if not bak.exists(): print(f"{CX} ABORT (nothing written): no .bak"); return
        F.write_text(bak.read_text()); print(f"{CK} REVERTED from pre177.bak"); return
    src = F.read_text()
    for old, _n, c in EDITS:
        got = src.count(old)
        if got != c: print(f"{CX} ABORT (nothing written): anchor x{got} (expected {c}): {old[:55]!r}"); return
    new = src
    for old, rep, _c in EDITS: new = new.replace(old, rep)
    if dry: print(f"{CK} DRY RUN OK - {len(EDITS)} anchors matched"); return
    bak = ROOT / "docs/.bak/ContextPanel.tsx.pre177.bak"
    bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(src); F.write_text(new)
    print(f"{CK} APPLIED ContextPanel.tsx - state-sort fix + sticky th + Tools line + preview width ({len(EDITS)} edits, .bak saved)")

if __name__ == "__main__":
    main()
