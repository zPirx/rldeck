#!/usr/bin/env python3
"""Jump-to-seq: ContextPanel seq cell dispatches ap-jump-to-seq; chat listens, scrolls convRef to data-seq bubble."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CK = "\u2705"; CX = "\u274c"
CP = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
AP = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"

# --- ContextPanel: make the seq cell a jump button in BOTH tables ---
CP_EDITS = [
    # Chat table seq cell (currently plain <td>{it.seq}</td> inside the sortedItems row)
    ('                  <tr key={it.event_id} className="cm-row" title={`id: ${it.event_id}`} onClick={() => setExpandedId((id) => (id === it.event_id ? null : it.event_id))}>\n'
     '                    <td>{it.seq}</td>',
     '                  <tr key={it.event_id} className="cm-row" title={`id: ${it.event_id}`} onClick={() => setExpandedId((id) => (id === it.event_id ? null : it.event_id))}>\n'
     '                    <td onClick={(e) => { e.stopPropagation(); jumpToSeq(it.seq); }} className="cm-jump" title="jump to this turn in chat">{it.seq}</td>', 1),
    # Pinned table seq cell
    ('                <tr key={`pin-${it.event_id}`} className="cm-row" title={`id: ${it.event_id}`}>\n'
     '                  <td>{it.seq}</td>',
     '                <tr key={`pin-${it.event_id}`} className="cm-row" title={`id: ${it.event_id}`}>\n'
     '                  <td onClick={(e) => { e.stopPropagation(); jumpToSeq(it.seq); }} className="cm-jump" title="jump to this turn in chat">{it.seq}</td>', 1),
    # helper + style: define jumpToSeq once (right after the component opens) and style the cell
    ('export function ContextPanel() {',
     'const jumpToSeq = (seq: number) => window.dispatchEvent(new CustomEvent("ap-jump-to-seq", { detail: seq }));\n'
     'export function ContextPanel() {', 1),
    ('        .cm-th-sort { cursor: pointer; }',
     '        .cm-jump { cursor: pointer; color: #3ba776; text-decoration: underline dotted; }\n'
     '        .cm-jump:hover { color: #5fd6a0; }\n'
     '        .cm-th-sort { cursor: pointer; }', 1),
]

# --- AutopilotPanel: wrap each bubble with data-seq + a window listener that scrolls ---
AP_EDITS = [
    # wrap MessageBubble with a data-seq node (one node per message, covers all branches)
    ('        {messages.map(msg => (\n'
     '          <MessageBubble key={msg.id} msg={msg} onToolToggle={handleToolToggle} onAction={handleBubbleAction}\n'
     '            menuOpen={openMenuId === msg.id} onMenuToggle={(id) => setOpenMenuId(cur => cur === id ? null : id)} />\n'
     '        ))}',
     '        {messages.map(msg => (\n'
     '          <div key={msg.id} data-seq={msg.seq ?? undefined}>\n'
     '            <MessageBubble msg={msg} onToolToggle={handleToolToggle} onAction={handleBubbleAction}\n'
     '              menuOpen={openMenuId === msg.id} onMenuToggle={(id) => setOpenMenuId(cur => cur === id ? null : id)} />\n'
     '          </div>\n'
     '        ))}', 1),
    # listener: scroll convRef to the matching data-seq; flash it; no-op if folded/absent
    ('  const convRef = useRef<HTMLDivElement>(null);',
     '  const convRef = useRef<HTMLDivElement>(null);\n'
     '  useEffect(() => {\n'
     '    const onJump = (e: Event) => {\n'
     '      const seq = (e as CustomEvent).detail;\n'
     '      const node = convRef.current?.querySelector(`[data-seq="${seq}"]`) as HTMLElement | null;\n'
     '      if (!node) return;  // folded/absent turn -> no-op\n'
     '      node.scrollIntoView({ block: "center", behavior: "smooth" });\n'
     '      node.style.transition = "background 0.15s"; node.style.background = "rgba(59,167,118,0.18)";\n'
     '      setTimeout(() => { node.style.background = ""; }, 900);\n'
     '    };\n'
     '    window.addEventListener("ap-jump-to-seq", onJump);\n'
     '    return () => window.removeEventListener("ap-jump-to-seq", onJump);\n'
     '  }, []);', 1),
]

def apply(path, edits, dry):
    src = path.read_text()
    for old, _n, c in edits:
        got = src.count(old)
        if got != c: return None, f"{path.name}: anchor x{got} (expected {c}): {old[:50]!r}"
    new = src
    for old, rep, _c in edits: new = new.replace(old, rep)
    return new, None

def main():
    dry = "--dry-run" in sys.argv
    if "--revert" in sys.argv:
        ok = True
        for p, tag in [(CP, "ContextPanel"), (AP, "AutopilotPanel")]:
            bak = ROOT / f"docs/.bak/{p.name}.pre181.bak"
            if bak.exists(): p.write_text(bak.read_text()); print(f"{CK} REVERTED {tag}")
            else: print(f"{CX} no .bak for {tag}"); ok = False
        return
    results = {}
    for p, edits in [(CP, CP_EDITS), (AP, AP_EDITS)]:
        new, err = apply(p, edits, dry)
        if err: print(f"{CX} ABORT (nothing written): {err}"); return
        results[p] = new
    if dry:
        print(f"{CK} DRY RUN OK - ContextPanel {len(CP_EDITS)} + AutopilotPanel {len(AP_EDITS)} anchors matched")
        return
    for p, new in results.items():
        bak = ROOT / f"docs/.bak/{p.name}.pre181.bak"
        bak.parent.mkdir(parents=True, exist_ok=True); bak.write_text(p.read_text()); p.write_text(new)
    print(f"{CK} APPLIED jump-to-seq across 2 files (.bak x2 saved)")

if __name__ == "__main__":
    main()
