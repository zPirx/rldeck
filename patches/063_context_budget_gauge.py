#!/usr/bin/env python3
"""patch063: ContextPanel ratio-bar -> used/n_ctx budget gauge (system/chat/tools segments + soft-threshold tick); fetch /server/props for n_ctx, read compact_threshold from localStorage; fix source=='exact' label bug. .tsx: anchor-count validated, HMR-verified."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend/src/components/workshop/ContextPanel.tsx"
BAK = ROOT / "docs/.bak" / "ContextPanel.tsx.pre063.bak"

EDITS = [
("type_tools",
 '''type Tokens = { system_prompt: number; conversation: number; total: number; source: string };''',
 '''type Tokens = { system_prompt: number; conversation: number; tools?: number; total: number; source: string };'''),

("state_nctx",
 '''  const [ctx, setCtx] = useState<Ctx>({ tokens: null, message_count: 0 });''',
 '''  const [ctx, setCtx] = useState<Ctx>({ tokens: null, message_count: 0 });
  const [nctx, setNctx] = useState(0);
  const [threshold, setThreshold] = useState(24000);'''),

("refresh_props",
 '''    fetch(`${AP_BASE}/system_prompt`).then((r) => r.json()).then((d) => setSysPrompt(typeof d.system_prompt === "string" ? d.system_prompt : "")).catch(() => {});''',
 '''    fetch(`${AP_BASE}/system_prompt`).then((r) => r.json()).then((d) => setSysPrompt(typeof d.system_prompt === "string" ? d.system_prompt : "")).catch(() => {});
    fetch(`/api/llm/server/props`).then((r) => r.json()).then((d) => setNctx(Number(d.n_ctx) || 0)).catch(() => setNctx(0));
    try { const _inf = JSON.parse(localStorage.getItem("rldeck_ap_inference") || "{}"); setThreshold(Number(_inf.compact_threshold) || 24000); } catch { setThreshold(24000); }'''),

("gpct_helper",
 '''  const pct = (n: number) => (tk && tk.total ? Math.round((n / tk.total) * 100) : 0);''',
 '''  const pct = (n: number) => (tk && tk.total ? Math.round((n / tk.total) * 100) : 0);
  const gpct = (n: number) => (nctx ? Math.min(100, (n / nctx) * 100) : 0);'''),

("css_bar_mark",
 '''        .cm-bar { display: flex; height: 6px; border-radius: 3px; overflow: hidden; background: rgba(255,255,255,0.06); }''',
 '''        .cm-bar { position: relative; display: flex; height: 8px; border-radius: 3px; overflow: hidden; background: rgba(255,255,255,0.06); }
        .cm-mark { position: absolute; top: 0; bottom: 0; width: 2px; background: #e0a13a; z-index: 2; }'''),

("sub_readout",
 '''budget gauge pending n_ctx''',
 '''{nctx ? `of ${fmt(nctx)} ctx (${Math.round((tk.total / nctx) * 100)}%)` : "LLM server down"}'''),

("source_fix",
 '''tk.source === "exact"''',
 '''tk.source === "server_exact"'''),

("seg_system",
 '''width: `${pct(tk.system_prompt)}%`, background: "#5b8fb0"''',
 '''width: `${gpct(tk.system_prompt)}%`, background: "#5b8fb0"'''),

("seg_chat_tools_mark",
 '''width: `${pct(tk.conversation)}%`, background: "#3ba776" }} />''',
 '''width: `${gpct(tk.conversation)}%`, background: "#3ba776" }} />
            <div className="cm-seg" style={{ width: `${gpct(tk.tools || 0)}%`, background: "#7e8aa0" }} />
            {nctx && threshold ? <div className="cm-mark" style={{ left: `${gpct(threshold)}%` }} title={`compaction at ${fmt(threshold)}`} /> : null}'''),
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
    if "gpct" in src:
        print(f"{CROSS} ABORT (nothing written): gpct already present (idempotent guard)")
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
        print(f"{GLASS} dry-run: all 9 anchors matched once; ratio bar -> used/n_ctx gauge (+{added} lines)")
        print(f"{CHECK} DRY RUN OK")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TARGET.write_text(new)
    print(f"{CHECK} APPLIED: Context budget gauge (used/n_ctx, 3 segments + threshold tick) + source-label fix (+{added} lines); backup {BAK.name}")


if __name__ == "__main__":
    main()
