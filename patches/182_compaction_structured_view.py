#!/usr/bin/env python3
"""Restructure Compactions: sortable fold table, L1/L2 tag, jump-to-seq, expandable folded-range drill."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
CK = "\u2705"; CX = "\u274c"

EDITS = [
    # 1) state: own sort for compactions + expanded fold + lazy folded-range cache
    ('  const chatSort = useSort();\n'
     '  const pinSort = useSort();',
     '  const chatSort = useSort();\n'
     '  const pinSort = useSort();\n'
     '  const compSort = useSort();\n'
     '  const [openFold, setOpenFold] = useState<string | null>(null);\n'
     '  const [foldRaw, setFoldRaw] = useState<Record<string, any[]>>({});\n'
     '  const toggleFold = (s: Summary) => {\n'
     '    const id = s.event_id;\n'
     '    setOpenFold((cur) => (cur === id ? null : id));\n'
     '    if (!foldRaw[id]) {\n'
     '      fetch(`${AP_BASE}/folded_range?from_seq=${s.covers_from_seq}&to_seq=${s.covers_to_seq}`)\n'
     '        .then((r) => r.json()).then((d) => setFoldRaw((m) => ({ ...m, [id]: Array.isArray(d.items) ? d.items : [] }))).catch(() => {});\n'
     '    }\n'
     '  };', 1),
    # 2) sorted folds (compSort.cmp expects Manifest-ish; map summary fields onto seq/tokens/state)
    ('  const sortedItems = [...items].sort(chatSort.cmp);\n'
     '  const sortedPinned = [...pinnedRows].sort(pinSort.cmp);',
     '  const sortedItems = [...items].sort(chatSort.cmp);\n'
     '  const sortedPinned = [...pinnedRows].sort(pinSort.cmp);\n'
     '  const sortedFolds = [...summaries].sort((a, b) => {\n'
     '    const k = compSort.key as string;\n'
     '    const av = k === "tokens" ? (a.summary_tokens || 0) : k === "state" ? a.level : a.covers_from_seq;\n'
     '    const bv = k === "tokens" ? (b.summary_tokens || 0) : k === "state" ? b.level : b.covers_from_seq;\n'
     '    return ((av as number) - (bv as number)) * compSort.dir;\n'
     '  });', 1),
    # 2b) useSort must expose key+dir for the fold comparator above
    ('    return { by, arr, cmp };',
     '    return { by, arr, cmp, key, dir };', 1),
    # 3) replace the flat fold list with a sortable table + expandable sub-rows
    ('        {summaries.length === 0 ? (\n'
     '          <div className="cm-pending">No compactions yet (session under the fold threshold).</div>\n'
     '        ) : (\n'
     '          summaries.map((s) => (\n'
     '            <div key={s.event_id} className="cm-sumrow">\n'
     '              <div className="cm-sumhead" title={!s.folded_tokens ? "raw size unknown (fold predates token_count - s9 backfill)" : undefined}>L{s.level} · seq {s.covers_from_seq}&#8594;{s.covers_to_seq} · folded {s.folded_tokens ? fmt(s.folded_tokens) : "?"} &#8594; summary {fmt(s.summary_tokens || 0)} tokens</div>\n'
     '              <div className="cm-sumprev">{s.preview}</div>\n'
     '            </div>\n'
     '          ))\n'
     '        )}',
     '        {summaries.length === 0 ? (\n'
     '          <div className="cm-pending">No compactions yet (session under the fold threshold).</div>\n'
     '        ) : (\n'
     '          <table className="cm-table">\n'
     '            <thead><tr>\n'
     '              <th className="cm-th-sort" onClick={() => compSort.by("state")}>lvl{compSort.arr("state")}</th>\n'
     '              <th className="cm-th-sort" onClick={() => compSort.by("seq")}>range{compSort.arr("seq")}</th>\n'
     '              <th className="cm-num">folded</th>\n'
     '              <th className="cm-th-sort cm-num" onClick={() => compSort.by("tokens")}>summary{compSort.arr("tokens")}</th>\n'
     '              <th></th>\n'
     '            </tr></thead>\n'
     '            <tbody>\n'
     '              {sortedFolds.map((s) => (\n'
     '                <React.Fragment key={s.event_id}>\n'
     '                  <tr className="cm-row" onClick={() => toggleFold(s)}>\n'
     '                    <td><span className={`cm-badge cm-lvl${s.level}`}>L{s.level}</span></td>\n'
     '                    <td><span className="cm-jump" title="jump to first folded turn" onClick={(e) => { e.stopPropagation(); jumpToSeq(s.covers_from_seq); }}>{s.covers_from_seq}</span>&#8594;{s.covers_to_seq}</td>\n'
     '                    <td className="cm-num cm-tok-sub" title={!s.folded_tokens ? "raw size unknown (pre-token_count fold - s9)" : undefined}>{s.folded_tokens ? fmt(s.folded_tokens) : "?"}</td>\n'
     '                    <td className="cm-num">{fmt(s.summary_tokens || 0)}</td>\n'
     '                    <td className="cm-num" style={{ opacity: 0.5 }}>{openFold === s.event_id ? "\\u25BC" : "\\u25B6"}</td>\n'
     '                  </tr>\n'
     '                  {openFold === s.event_id ? (\n'
     '                    <tr><td colSpan={5}>\n'
     '                      <div className="cm-detail">{s.preview || "(no summary preview)"}</div>\n'
     '                      <div style={{ marginTop: 6 }}>\n'
     '                        {foldRaw[s.event_id] === undefined ? <span className="cm-sub">loading original turns\\u2026</span>\n'
     '                          : foldRaw[s.event_id].length === 0 ? <span className="cm-sub">(no raw turns returned)</span>\n'
     '                          : foldRaw[s.event_id].map((t: any, k: number) => (\n'
     '                              <div key={k} className="cm-foldturn"><span style={{ color: "var(--accent)" }}>{t.role}</span>: {String(t.content || "").slice(0, 200)}</div>\n'
     '                            ))}\n'
     '                      </div>\n'
     '                    </td></tr>\n'
     '                  ) : null}\n'
     '                </React.Fragment>\n'
     '              ))}\n'
     '            </tbody>\n'
     '          </table>\n'
     '        )}', 1),
    # 4) CSS: level badges + folded-turn rows
    ('        .cm-jump { cursor: pointer; color: #3ba776; text-decoration: underline dotted; }',
     '        .cm-lvl1 { background: rgba(110,107,138,0.3); color: #b0aede; }\n'
     '        .cm-lvl2 { background: rgba(224,161,58,0.25); color: #e0a13a; }\n'
     '        .cm-foldturn { margin: 3px 0 3px 8px; padding-left: 8px; border-left: 2px solid rgba(255,255,255,0.12); opacity: 0.8; font-size: 10px; }\n'
     '        .cm-jump { cursor: pointer; color: #3ba776; text-decoration: underline dotted; }', 1),
]

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        bak = ROOT / "docs/.bak/ContextPanel.tsx.pre182.bak"
        if not bak.exists(): print(f"{CX} ABORT (nothing written): no .bak"); return
        F.write_text(bak.read_text()); print(f"{CK} REVERTED from pre182.bak"); return
    src = F.read_text()
    for old, _n, c in EDITS:
        got = src.count(old)
        if got != c: print(f"{CX} ABORT (nothing written): anchor x{got} (expected {c}): {old[:50]!r}"); return
    new = src
    for old, rep, _c in EDITS: new = new.replace(old, rep)
    if dry: print(f"{CK} DRY RUN OK - {len(EDITS)} anchors matched"); return
    bak = ROOT / "docs/.bak/ContextPanel.tsx.pre182.bak"
    bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(src); F.write_text(new)
    print(f"{CK} APPLIED ContextPanel.tsx - structured Compactions (sortable table, L-tag, jump, folded-range drill) ({len(EDITS)} edits, .bak saved)")

if __name__ == "__main__":
    main()
