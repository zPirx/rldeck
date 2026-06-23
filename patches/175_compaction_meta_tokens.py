#!/usr/bin/env python3
"""Give Compactions the grey Meta header like other Sections; relabel per-fold delta (0=old-fold unknown)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
import sys; sys.argv  # noop

CK = "\u2705"; CX = "\u274c"

EDITS = [
    # 1) Meta gains optional grey prop -> subset color (mirrors Pinned cm-tok-sub), no new CSS class.
    (
        'function Meta({ tokens, pct, sub }: { tokens: number; pct?: number; sub?: string }) {\n'
        '  return (\n'
        '    <span className="cm-meta-stack">\n'
        '      <span className="cm-meta-tok">{fmt(tokens)} tokens</span>',
        'function Meta({ tokens, pct, sub, grey }: { tokens: number; pct?: number; sub?: string; grey?: boolean }) {\n'
        '  return (\n'
        '    <span className="cm-meta-stack">\n'
        '      <span className="cm-meta-tok" style={grey ? { color: "var(--text3, #888)" } : undefined}>{fmt(tokens)} tokens</span>',
        1,
    ),
    # 2) Compactions Section: grey Meta header (subset of Chat); drop token math from count string.
    (
        '      <Section title="Compactions" defaultOpen={summaries.length > 0}\n'
        '        count={summaries.length ? `${summaries.length} folds \u00b7 ${fmt(summaries.reduce((a, s) => a + (s.folded_tokens || 0), 0))} \\u2192 ${fmt(summaries.reduce((a, s) => a + (s.summary_tokens || 0), 0))} tokens` : "0 folds"}>',
        '      <Section title="Compactions" defaultOpen={summaries.length > 0}\n'
        '        count={summaries.length ? `${summaries.length} folds` : "0 folds"}\n'
        '        meta={summaries.length ? <Meta grey tokens={summaries.reduce((a, s) => a + (s.summary_tokens || 0), 0)} sub="counted within Chat" /> : undefined}>',
        1,
    ),
    # 3) Per-fold line: clear folded->summary labels; 0 raw = unknown (old fold), see s9 backfill.
    (
        '              <div className="cm-sumhead">L{s.level} \u00b7 seq {s.covers_from_seq}&#8594;{s.covers_to_seq} \u00b7 {fmt(s.folded_tokens || 0)} &#8594; {fmt(s.summary_tokens || 0)} tokens</div>',
        '              <div className="cm-sumhead" title={!s.folded_tokens ? "raw size unknown (fold predates token_count - s9 backfill)" : undefined}>L{s.level} \u00b7 seq {s.covers_from_seq}&#8594;{s.covers_to_seq} \u00b7 folded {s.folded_tokens ? fmt(s.folded_tokens) : "?"} &#8594; summary {fmt(s.summary_tokens || 0)} tokens</div>',
        1,
    ),
]

def main():
    dry = "--dry-run" in sys.argv
    rev = "--revert" in sys.argv
    bak = ROOT / "docs/.bak/ContextPanel.tsx.pre175.bak"
    if rev:
        if not bak.exists():
            print(f"{CX} ABORT (nothing written): no .bak"); return
        F.write_text(bak.read_text()); print(f"{CK} REVERTED ContextPanel.tsx from pre175.bak"); return

    src = F.read_text()
    for old, _new, n in EDITS:
        c = src.count(old)
        if c != n:
            print(f"{CX} ABORT (nothing written): anchor x{c} (expected {n}): {old[:60]!r}"); return
    new = src
    for old, rep, _n in EDITS:
        new = new.replace(old, rep)

    if dry:
        print(f"{CK} DRY RUN OK - 3 anchors matched, {len(EDITS)} edits ready")
        return
    bak.parent.mkdir(parents=True, exist_ok=True)
    bak.write_text(src)
    F.write_text(new)
    print(f"{CK} APPLIED ContextPanel.tsx - Meta+grey, Compactions header, per-fold relabel (3 edits, .bak saved)")

if __name__ == "__main__":
    import sys
    main()
