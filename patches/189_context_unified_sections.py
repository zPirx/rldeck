#!/usr/bin/env python3
"""Context panel unify: tool_count in /context; item-count headers; indent within-chat children; zeroed Files/Skills Metas; system-prompt count; uniform header height; drop sums-to-total tag. (block reorder = patch 190)"""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TSX = ROOT / "frontend" / "src" / "components" / "workshop" / "ContextPanel.tsx"
RTR = ROOT / "apps" / "rldeck" / "api" / "routers" / "autopilot.py"
TSX_BAK = ROOT / "docs" / ".bak" / "ContextPanel.tsx.pre189.bak"
RTR_BAK = ROOT / "docs" / ".bak" / "autopilot.py.pre189.bak"

CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"

# --- backend: add tool_count to /context return ---
RTR_ANCHOR = '        "message_count":  len(manager.get_history()),'
RTR_REPL = ('        "message_count":  len(manager.get_history()),\n'
            '        "tool_count":     len(manager.get_tool_schemas()),')

# --- frontend edits (in-place; no block move) ---
TSX_EDITS = [
    ('function Section({ title, count, meta, defaultOpen, dim, children }: {',
     'function Section({ title, count, meta, defaultOpen, dim, indent, children }: {', 1),
    ('  title: string; count?: ReactNode; meta?: ReactNode; defaultOpen?: boolean; dim?: boolean; children: ReactNode;',
     '  title: string; count?: ReactNode; meta?: ReactNode; defaultOpen?: boolean; dim?: boolean; indent?: boolean; children: ReactNode;', 1),
    ('    <div className={`cm-sec${dim ? " cm-sec--dim" : ""}`}>',
     '    <div className={`cm-sec${dim ? " cm-sec--dim" : ""}${indent ? " cm-sec--indent" : ""}`}>', 1),
    # CSS: replace the dead tag block with indent + uniform-height rules
    ('        .cm-tag { font-size: 9px; padding: 1px 5px; border-radius: 4px; font-family: var(--font-mono, monospace); margin-right: 6px; white-space: nowrap; }',
     '        .cm-sec--indent { margin-left: 16px; border-left: 2px solid rgba(255,255,255,0.12); }', 1),
    ('        .cm-tag-sum { background: rgba(55,138,221,0.18); color: var(--text2, #9cc4ef); }', '', 1),
    ('        .cm-tag-within { background: rgba(255,255,255,0.05); color: var(--text3, #888); border: 1px solid rgba(255,255,255,0.1); }', '', 1),
    ('        .cm-sec-head { display: flex; align-items: center; gap: 8px; padding: 7px 10px; cursor: pointer; background: rgba(255,255,255,0.03); user-select: none; }',
     '        .cm-sec-head { display: flex; align-items: center; gap: 8px; padding: 7px 10px; min-height: 32px; box-sizing: border-box; cursor: pointer; background: rgba(255,255,255,0.03); user-select: none; }', 1),
    # Meta: drop the tag prop + its rendering
    ('function Meta({ tokens, pct, sub, grey, tag }: { tokens: number; pct?: number; sub?: string; grey?: boolean; tag?: "sum" | "within" }) {',
     'function Meta({ tokens, pct, sub, grey }: { tokens: number; pct?: number; sub?: string; grey?: boolean }) {', 1),
    ('      {tag === "sum" ? <span className="cm-tag cm-tag-sum" title="Added into the header total">sums to total</span> : null}\n'
     '      {tag === "within" ? <span className="cm-tag cm-tag-within" title="A slice of Chat - already inside the chat total, not added again">within chat</span> : null}\n'
     '      <span className="cm-meta-tok"',
     '      <span className="cm-meta-tok"', 1),
    # tool_count state + fetch (anchor on counts reducer)
    ('  const counts = items.reduce((a, it) => {',
     '  const [toolCount, setToolCount] = useState(0);\n'
     '  useEffect(() => { fetch(`${AP_BASE}/context`).then(r => r.json()).then(d => setToolCount(Number(d.tool_count) || 0)).catch(() => {}); }, []);\n'
     '  const counts = items.reduce((a, it) => {', 1),
    # Instructions: count "1 source", drop tag
    ('      <Section title="Instructions" defaultOpen count="system prompt"\n'
     '        meta={tk ? <Meta tag="sum" tokens={tk.system_prompt} pct={pct(tk.system_prompt)} /> : undefined}>',
     '      <Section title="Instructions" defaultOpen count="1 source"\n'
     '        meta={tk ? <Meta tokens={tk.system_prompt} pct={pct(tk.system_prompt)} /> : undefined}>', 1),
    # Tool schemas: "N tools", drop dim + caption desc, drop tag
    ('      <Section title="Tool schemas" count="every-call overhead" dim\n'
     '        meta={tk && tk.tools ? <Meta tag="sum" tokens={tk.tools} pct={pct(tk.tools)} /> : undefined}>\n'
     '        <div className="cm-pending">Fixed per-request cost: {fmt(tk?.tools || 0)} tokens of tool definitions sent every call, regardless of conversation. Part of the total, separate from chat.</div>\n'
     '      </Section>',
     '      <Section title="Tool schemas" count={`${toolCount} tools`}\n'
     '        meta={tk ? <Meta tokens={tk.tools || 0} pct={pct(tk.tools || 0)} /> : undefined}>\n'
     '        <div className="cm-pending">Fixed per-request cost sent every call, regardless of conversation. Part of the total, separate from chat.</div>\n'
     '      </Section>', 1),
    # Files: "0 files" + zeroed Meta
    ('      <Section title="Files" count="empty" dim>',
     '      <Section title="Files" count="0 files"\n'
     '        meta={<Meta tokens={0} pct={0} />}>', 1),
    # Skills: "0 skills" + zeroed Meta
    ('      <Section title="Skills" count="empty" dim>',
     '      <Section title="Skills" count="0 skills"\n'
     '        meta={<Meta tokens={0} pct={0} />}>', 1),
    # Chat Meta: drop tag
    ('        meta={tk ? <Meta tag="sum" tokens={tk.conversation} pct={pct(tk.conversation)} /> : undefined}>',
     '        meta={tk ? <Meta tokens={tk.conversation} pct={pct(tk.conversation)} /> : undefined}>', 1),
    # Pinned: indent + drop tag
    ('      <Section title="Pinned" defaultOpen={pinnedRows.length > 0} count={`${pinnedRows.length} pinned`}\n'
     '        meta={pinnedRows.length ? <Meta grey tag="within" tokens={pinnedRows.reduce((a, it) => a + (it.token_count || 0), 0)} /> : undefined}>',
     '      <Section title="Pinned" indent defaultOpen={pinnedRows.length > 0} count={`${pinnedRows.length} pinned`}\n'
     '        meta={pinnedRows.length ? <Meta grey tokens={pinnedRows.reduce((a, it) => a + (it.token_count || 0), 0)} /> : undefined}>', 1),
    # Compactions: indent + drop tag
    ('      <Section title="Compactions" defaultOpen={summaries.length > 0}\n'
     '        count={summaries.length ? `${summaries.length} folds` : "0 folds"}\n'
     '        meta={summaries.length ? <Meta grey tag="within" tokens={summaries.reduce((a, s) => a + (s.summary_tokens || 0), 0)} /> : undefined}>',
     '      <Section title="Compactions" indent defaultOpen={summaries.length > 0}\n'
     '        count={summaries.length ? `${summaries.length} folds` : "0 folds"}\n'
     '        meta={summaries.length ? <Meta grey tokens={summaries.reduce((a, s) => a + (s.summary_tokens || 0), 0)} /> : undefined}>', 1),
]


def main():
    dry = "--dry-run" in sys.argv
    revert = "--revert" in sys.argv
    if revert:
        if not (TSX_BAK.exists() and RTR_BAK.exists()):
            print(f"{CROSS} ABORT (nothing written): missing .bak"); return
        TSX.write_text(TSX_BAK.read_text()); RTR.write_text(RTR_BAK.read_text())
        print(f"REVERTED tsx + router {CHECK}"); return

    tsx = TSX.read_text(); rtr = RTR.read_text()

    if rtr.count(RTR_ANCHOR) != 1:
        print(f"{CROSS} ABORT (nothing written): router anchor x{rtr.count(RTR_ANCHOR)}"); return
    for anchor, _, want in TSX_EDITS:
        got = tsx.count(anchor)
        if got != want:
            print(f"{CROSS} ABORT (nothing written): tsx anchor x{got}!={want}: {anchor[:54]!r}"); return

    rout = rtr.replace(RTR_ANCHOR, RTR_REPL, 1)
    try:
        ast.parse(rout)
    except SyntaxError as e:
        print(f"{CROSS} ABORT (nothing written): router ast.parse - {e}"); return

    tout = tsx
    for anchor, repl, _ in TSX_EDITS:
        tout = tout.replace(anchor, repl, 1)

    if dry:
        print(f"{GLASS} DRY RUN OK {CHECK}  router +1 (ast clean); tsx {len(TSX_EDITS)} edits (tsc via Vite)")
        return

    for bak, src in ((TSX_BAK, tsx), (RTR_BAK, rtr)):
        bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(src)
    TSX.write_text(tout); RTR.write_text(rout)
    print(f"APPLIED {CHECK}  tool_count in /context; {len(TSX_EDITS)} tsx edits -> ContextPanel.tsx; .baks written")


if __name__ == "__main__":
    main()
