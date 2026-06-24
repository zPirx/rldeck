#!/usr/bin/env python3
"""Context panel: badge the 3 summands (instructions/tools/chat = total) vs the 2 within-chat subsets (pinned/compactions); reword tool-schema caption. (visual-only, no token math change)"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # s14 (no apps import here, kept for convention)

TGT = ROOT / "frontend" / "src" / "components" / "workshop" / "ContextPanel.tsx"
BAK = ROOT / "docs" / ".bak" / "ContextPanel.tsx.pre188.bak"

CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"

# Each edit: (anchor, replacement, expected_count). Short ASCII anchors.
EDITS = [
    # 1. Meta gains an optional `tag` prop (badge text) rendered as a small pill.
    ('function Meta({ tokens, pct, sub, grey }: { tokens: number; pct?: number; sub?: string; grey?: boolean }) {',
     'function Meta({ tokens, pct, sub, grey, tag }: { tokens: number; pct?: number; sub?: string; grey?: boolean; tag?: "sum" | "within" }) {',
     1),
    # 2. render the badge before the token span (inside Meta's returned markup)
    ('      <span className="cm-meta-tok" style={grey ? { color: "var(--text3, #888)" } : undefined}>{fmt(tokens)} tokens</span>',
     '      {tag === "sum" ? <span className="cm-tag cm-tag-sum" title="Added into the header total">sums to total</span> : null}\n'
     '      {tag === "within" ? <span className="cm-tag cm-tag-within" title="A slice of Chat - already inside the chat total, not added again">within chat</span> : null}\n'
     '      <span className="cm-meta-tok" style={grey ? { color: "var(--text3, #888)" } : undefined}>{fmt(tokens)} tokens</span>',
     1),
    # 3. badge styles (append next to cm-mini-btn rule)
    ('        .cm-mini-btn:hover { background: rgba(255,255,255,0.15); color: var(--text, #ddd); }',
     '        .cm-mini-btn:hover { background: rgba(255,255,255,0.15); color: var(--text, #ddd); }\n'
     '        .cm-tag { font-size: 9px; padding: 1px 5px; border-radius: 4px; font-family: var(--font-mono, monospace); margin-right: 6px; white-space: nowrap; }\n'
     '        .cm-tag-sum { background: rgba(55,138,221,0.18); color: var(--text2, #9cc4ef); }\n'
     '        .cm-tag-within { background: rgba(255,255,255,0.05); color: var(--text3, #888); border: 1px solid rgba(255,255,255,0.1); }',
     1),
    # 4. Instructions = summand
    ('        meta={tk ? <Meta tokens={tk.system_prompt} pct={pct(tk.system_prompt)} /> : undefined}>',
     '        meta={tk ? <Meta tag="sum" tokens={tk.system_prompt} pct={pct(tk.system_prompt)} /> : undefined}>',
     1),
    # 5. Tool schemas = summand (was grey - it is NOT a subset of chat; drop grey, add sum tag)
    ('        meta={tk && tk.tools ? <Meta grey tokens={tk.tools} pct={pct(tk.tools)} /> : undefined}>',
     '        meta={tk && tk.tools ? <Meta tag="sum" tokens={tk.tools} pct={pct(tk.tools)} /> : undefined}>',
     1),
    # 6. Tool-schema caption reword
    ('        <div className="cm-pending">The {fmt(tk?.tools || 0)} tokens of tool definitions sent on every request (not a chat turn). Counts toward the header total.</div>',
     '        <div className="cm-pending">Fixed per-request cost: {fmt(tk?.tools || 0)} tokens of tool definitions sent every call, regardless of conversation. Part of the total, separate from chat.</div>',
     1),
    # 7. Chat = summand
    ('        meta={tk ? <Meta tokens={tk.conversation} pct={pct(tk.conversation)} /> : undefined}>',
     '        meta={tk ? <Meta tag="sum" tokens={tk.conversation} pct={pct(tk.conversation)} /> : undefined}>',
     1),
    # 8. Pinned = within-chat subset (keep grey, add within tag)
    ('        meta={pinnedRows.length ? <Meta grey tokens={pinnedRows.reduce((a, it) => a + (it.token_count || 0), 0)} sub="counted within Chat" /> : undefined}>',
     '        meta={pinnedRows.length ? <Meta grey tag="within" tokens={pinnedRows.reduce((a, it) => a + (it.token_count || 0), 0)} /> : undefined}>',
     1),
    # 9. Compactions = within-chat subset
    ('        meta={summaries.length ? <Meta grey tokens={summaries.reduce((a, s) => a + (s.summary_tokens || 0), 0)} sub="counted within Chat" /> : undefined}>',
     '        meta={summaries.length ? <Meta grey tag="within" tokens={summaries.reduce((a, s) => a + (s.summary_tokens || 0), 0)} /> : undefined}>',
     1),
]


def main():
    dry = "--dry-run" in sys.argv
    revert = "--revert" in sys.argv

    if revert:
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak")
            return
        TGT.write_text(BAK.read_text())
        print(f"REVERTED {TGT.name} from .bak {CHECK}")
        return

    src = TGT.read_text()
    for anchor, _, want in EDITS:
        got = src.count(anchor)
        if got != want:
            print(f"{CROSS} ABORT (nothing written): anchor x{got}!={want}: {anchor[:54]!r}")
            return

    out = src
    for anchor, repl, _ in EDITS:
        out = out.replace(anchor, repl, 1)

    if dry:
        print(f"{GLASS} DRY RUN OK {CHECK}  {len(EDITS)} edits matched (tsc deferred to Vite/post-apply)")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TGT.write_text(out)
    print(f"APPLIED {CHECK}  {len(EDITS)} edits -> {TGT.name} (+{len(out)-len(src)} chars); .bak written")


if __name__ == "__main__":
    main()
