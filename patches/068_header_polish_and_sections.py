#!/usr/bin/env python3
"""patch068: header readout -> 'X tokens | compaction N | max n_ctx (P% of max)' (drop estimate + msg counter); gauge -> single used-fill + threshold tick (drop confusing 3 segments); server-down note; remove cm-header border; persist Section open-state by title. .tsx anchor-count validated, HMR-verified."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
BAK = ROOT / "docs/.bak" / "ContextPanel.tsx.pre068.bak"

EDITS = [
("readout",
 '''{tk ? <span className="cm-sub">{tk.source === "server_exact" ? "server-exact" : "estimate"} \u00b7 {ctx.message_count} msgs \u00b7 {nctx ? `of ${fmt(nctx)} ctx (${Math.round((tk.total / nctx) * 100)}%)` : "LLM server down"}</span> : null}''',
 '''{tk ? <span className="cm-sub">compaction {fmt(threshold)}{nctx ? ` | max ${fmt(nctx)} (${Math.round((tk.total / nctx) * 100)}% of max)` : " | LLM server not running - start it for the budget gauge"}</span> : null}'''),

("seg_used",
 '''width: `${gpct(tk.conversation)}%`, background: "#3ba776"''',
 '''width: `${gpct(tk.total)}%`, background: "#3ba776"'''),

("drop_seg_system",
 '''<div className="cm-seg" style={{ width: `${gpct(tk.system_prompt)}%`, background: "#5b8fb0" }} />''',
 ''),

("drop_seg_tools",
 '''<div className="cm-seg" style={{ width: `${gpct(tk.tools || 0)}%`, background: "#7e8aa0" }} />''',
 ''),

("drop_border",
 '''        .cm-header { display: flex; flex-direction: column; gap: 6px; padding-bottom: 8px; border-bottom: 1px solid rgba(255,255,255,0.08); flex-shrink: 0; }''',
 '''        .cm-header { display: flex; flex-direction: column; gap: 6px; padding-bottom: 8px; flex-shrink: 0; }'''),

("section_state",
 '''  const [open, setOpen] = useState(!!defaultOpen);''',
 '''  const _k = `cm_sec_open_${title}`;
  const [open, setOpen] = useState(() => { const v = localStorage.getItem(_k); return v === null ? !!defaultOpen : v === "1"; });'''),

("section_toggle",
 '''onClick={() => setOpen((o) => !o)}''',
 '''onClick={() => setOpen((o) => { const n = !o; localStorage.setItem(_k, n ? "1" : "0"); return n; })}'''),
]

CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"

    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no backup at {BAK}")
            return
        TARGET.write_text(BAK.read_text())
        print(f"{CHECK} REVERTED ContextPanel.tsx from {BAK.name}")
        return

    src = TARGET.read_text()
    if "cm_sec_open_" in src:
        print(f"{CROSS} ABORT (nothing written): already applied (idempotent guard)")
        return

    new = src
    for name, anchor, repl in EDITS:
        c = new.count(anchor)
        if c != 1:
            print(f"{CROSS} ABORT (nothing written): {name} anchor count {c} != 1")
            return
        new = new.replace(anchor, repl, 1)

    added = new.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print(f"{GLASS} dry-run: all 7 anchors matched once; header readout + single-fill gauge + server note + sections persisted (+{added} lines)")
        print(f"{CHECK} DRY RUN OK")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TARGET.write_text(new)
    print(f"{CHECK} APPLIED: readout=compaction|max (% of max); single used-fill gauge; server-down note; border gone; Section state persisted (+{added} lines); backup {BAK.name}")


if __name__ == "__main__":
    main()
