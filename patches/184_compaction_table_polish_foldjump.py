#!/usr/bin/env python3
"""Compaction table: drop arrow col, range-as-link, lvl after range, 'summary tokens' label, full-width detail; fix fold jump via data-fold-from."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CK = "\u2705"; CX = "\u274c"
CP = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
AP = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"

CP_EDITS = [
    # 1) thead: range, lvl (after range), folded, summary tokens; drop trailing empty th
    ('            <thead><tr>\n'
     '              <th className="cm-th-sort" onClick={() => compSort.by("state")}>lvl{compSort.arr("state")}</th>\n'
     '              <th className="cm-th-sort" onClick={() => compSort.by("seq")}>range{compSort.arr("seq")}</th>\n'
     '              <th className="cm-num">folded</th>\n'
     '              <th className="cm-th-sort cm-num" onClick={() => compSort.by("tokens")}>summary{compSort.arr("tokens")}</th>\n'
     '              <th></th>\n'
     '            </tr></thead>',
     '            <thead><tr>\n'
     '              <th className="cm-th-sort" onClick={() => compSort.by("seq")}>range{compSort.arr("seq")}</th>\n'
     '              <th className="cm-th-sort" onClick={() => compSort.by("state")}>lvl{compSort.arr("state")}</th>\n'
     '              <th className="cm-num">folded</th>\n'
     '              <th className="cm-th-sort cm-num" onClick={() => compSort.by("tokens")}>summary tokens{compSort.arr("tokens")}</th>\n'
     '            </tr></thead>', 1),
    # 2) row: range as the whole jump link, lvl after, drop arrow td; colSpan 4
    ('                  <tr className="cm-row" onClick={() => toggleFold(s)}>\n'
     '                    <td><span className={`cm-badge cm-lvl${s.level}`}>L{s.level}</span></td>\n'
     '                    <td><span className="cm-jump" title="jump to first folded turn" onClick={(e) => { e.stopPropagation(); jumpToSeq(s.covers_from_seq); }}>{s.covers_from_seq}</span>&#8594;{s.covers_to_seq}</td>\n'
     '                    <td className="cm-num cm-tok-sub" title={!s.folded_tokens ? "raw size unknown (pre-token_count fold - s9)" : undefined}>{s.folded_tokens ? fmt(s.folded_tokens) : "?"}</td>\n'
     '                    <td className="cm-num">{fmt(s.summary_tokens || 0)}</td>\n'
     '                    <td className="cm-num" style={{ opacity: 0.5 }}>{openFold === s.event_id ? "\\u25BC" : "\\u25B6"}</td>\n'
     '                  </tr>',
     '                  <tr className="cm-row" onClick={() => toggleFold(s)}>\n'
     '                    <td className="cm-jump" title="jump to this compaction in chat" onClick={(e) => { e.stopPropagation(); jumpToSeq(s.covers_from_seq); }}>{s.covers_from_seq}&#8594;{s.covers_to_seq}</td>\n'
     '                    <td><span className={`cm-badge cm-lvl${s.level}`}>L{s.level}</span></td>\n'
     '                    <td className="cm-num cm-tok-sub" title={!s.folded_tokens ? "raw token size of folded turns unknown (fold predates token_count - s9)" : "raw token size of the folded turns"}>{s.folded_tokens ? fmt(s.folded_tokens) : "?"}</td>\n'
     '                    <td className="cm-num">{fmt(s.summary_tokens || 0)}</td>\n'
     '                  </tr>', 1),
    # 3) detail row: colSpan 4 (was 5), full-width auto-fit
    ('                    <tr><td colSpan={5}>\n'
     '                      <div className="cm-detail">{s.preview || "(no summary preview)"}</div>',
     '                    <tr><td colSpan={4}>\n'
     '                      <div className="cm-detail" style={{ width: "100%", boxSizing: "border-box" }}>{s.preview || "(no summary preview)"}</div>', 1),
]

AP_EDITS = [
    # 4) tag the compaction container with its fold range start
    ('function CompactionContainer({ msg }: { msg: Message }) {',
     'function CompactionContainer({ msg }: { msg: Message }) {  // data-fold-from set on wrapper below', 1),
    ('    <div className="ap-msg" style={{ padding: "2px 10px" }}>',
     '    <div className="ap-msg" data-fold-from={msg.coversFrom ?? undefined} style={{ padding: "2px 10px" }}>', 1),
    # 5) listener: fall back to data-fold-from when no data-seq bubble (folded turn lives in a container)
    ('      const node = convRef.current?.querySelector(`[data-seq="${seq}"]`) as HTMLElement | null;\n'
     '      if (!node) return;  // folded/absent turn -> no-op',
     '      let node = convRef.current?.querySelector(`[data-seq="${seq}"]`) as HTMLElement | null;\n'
     '      if (!node) node = convRef.current?.querySelector(`[data-fold-from="${seq}"]`) as HTMLElement | null;\n'
     '      if (!node) return;  // truly absent -> no-op', 1),
]

def apply(path, edits):
    src = path.read_text()
    for old, _n, c in edits:
        got = src.count(old)
        if got != c: return None, f"{path.name}: anchor x{got} (expected {c}): {old[:48]!r}"
    new = src
    for old, rep, _c in edits: new = new.replace(old, rep)
    return new, None

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        for p in (CP, AP):
            bak = ROOT / f"docs/.bak/{p.name}.pre184.bak"
            if bak.exists(): p.write_text(bak.read_text()); print(f"{CK} REVERTED {p.name}")
            else: print(f"{CX} no .bak for {p.name}")
        return
    results = {}
    for p, edits in [(CP, CP_EDITS), (AP, AP_EDITS)]:
        new, err = apply(p, edits)
        if err: print(f"{CX} ABORT (nothing written): {err}"); return
        results[p] = new
    if dry: print(f"{CK} DRY RUN OK - ContextPanel {len(CP_EDITS)} + AutopilotPanel {len(AP_EDITS)} anchors matched"); return
    for p, new in results.items():
        bak = ROOT / f"docs/.bak/{p.name}.pre184.bak"
        bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(p.read_text()); p.write_text(new)
    print(f"{CK} APPLIED 184 across 2 files - compaction table polish + fold-jump (.bak x2 saved)")

if __name__ == "__main__":
    main()
