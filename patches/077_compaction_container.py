#!/usr/bin/env python3
"""077: render compaction as a collapsible chat container (title + seq span -> summary -> 'show original' -> /folded_range). Folded raw stays out of chat until expanded. tsx; typecheck via Vite."""
import sys, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
TARGET  = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK_DIR = ROOT / "docs/.bak"
BAK     = BAK_DIR / "AutopilotPanel.tsx.pre077.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

CONTAINER = '''function CompactionContainer({ msg }: { msg: Message }) {
  const [folded, setFolded] = useState<{ seq: number; role: string; content: string }[] | null>(null);
  const [loading, setLoading] = useState(false);
  const title = (msg.content || "").trim().replace(/^[#*\\d.\\s]+/, "").split(/\\s+/).slice(0, 6).join(" ");
  const showOriginal = () => {
    if (folded) { setFolded(null); return; }
    setLoading(true);
    fetch(`${AP_BASE}/folded_range?from_seq=${msg.coversFrom}&to_seq=${msg.coversTo}`)
      .then(r => r.json()).then(d => setFolded(d.items ?? [])).catch(() => setFolded([])).finally(() => setLoading(false));
  };
  return (
    <div className="ap-msg" style={{ padding: "2px 10px" }}>
      <details style={{ border: "1px solid var(--border, rgba(255,255,255,0.12))", borderRadius: 8, background: "rgba(255,255,255,0.03)", fontSize: 12 }}>
        <summary style={{ cursor: "pointer", padding: "6px 10px", color: "var(--text3)", userSelect: "none" }}>
          {"\\u25be"} Compacted seq {msg.coversFrom}{"\\u2192"}{msg.coversTo} \\u00b7 <span style={{ opacity: 0.8 }}>{title}\\u2026</span>
        </summary>
        <div style={{ padding: "8px 12px", borderTop: "1px solid rgba(255,255,255,0.08)" }}>
          <div style={{ whiteSpace: "pre-wrap", opacity: 0.9 }}>{msg.content}</div>
          <button onClick={showOriginal} className="ap-session-btn" style={{ marginTop: 8, fontSize: 11 }}>
            {loading ? "loading\\u2026" : folded ? "hide original" : `show original seq ${msg.coversFrom}\\u2192${msg.coversTo}`}
          </button>
          {folded && folded.map((t, k) => (
            <div key={k} style={{ marginTop: 6, paddingLeft: 8, borderLeft: "2px solid rgba(255,255,255,0.1)", opacity: 0.7 }}>
              <span style={{ color: "var(--accent)" }}>{t.role}</span>: {t.content}
            </div>
          ))}
        </div>
      </details>
    </div>
  );
}

'''

OLD_FETCH = (
    "    fetch(`${AP_BASE}/history`)\n"
    "      .then(r => r.json())\n"
    "      .then(d => {\n"
    "        const hist: Message[] = [];\n"
    "        const calls: Record<string, { name: string; args: any }> = {};\n"
    "        let i = 0;\n"
    "        for (const m of (d.history ?? [])) {"
)
NEW_FETCH = (
    "    Promise.all([\n"
    "      fetch(`${AP_BASE}/history`).then(r => r.json()).catch(() => ({ history: [] })),\n"
    "      fetch(`${AP_BASE}/history_ui`).then(r => r.json()).catch(() => ({ items: [] })),\n"
    "    ])\n"
    "      .then(([d, hui]: any[]) => {\n"
    "        const comps = (hui.items ?? []).filter((it: any) => it.kind === \"compaction\");\n"
    "        let ci = 0;\n"
    "        const hist: Message[] = [];\n"
    "        const calls: Record<string, { name: string; args: any }> = {};\n"
    "        let i = 0;\n"
    "        for (const m of (d.history ?? [])) {"
)

OLD_USERIF = '          if (m.role === "user" && (m.content ?? "").trim()) {'
NEW_USERIF = (
    '          if (m.role === "user" && (m.content ?? "").startsWith("[Continuation of prior session")) {\n'
    '            continue;\n'
    '          } else if (m.role === "user" && (m.content ?? "").startsWith("[System: Summary of earlier conversation]")) {\n'
    '            const _c = comps[ci++] || {};\n'
    '            hist.push({ id: `h${i++}`, role: "compaction", content: _c.content ?? "",\n'
    '              coversFrom: _c.covers_from_seq, coversTo: _c.covers_to_seq });\n'
    '          } else if (m.role === "user" && (m.content ?? "").trim()) {'
)

EDITS = [
    ('add "compaction" to MsgRole',
     'type MsgRole = "user" | "assistant" | "tool" | "system";',
     'type MsgRole = "user" | "assistant" | "tool" | "system" | "compaction";', 1),
    ("add covers fields to Message",
     "  thinking?: boolean;       // streaming indicator",
     "  thinking?: boolean;       // streaming indicator\n  coversFrom?: number;      // compaction: folded seq range start\n  coversTo?:   number;      // compaction: folded seq range end", 1),
    ("insert CompactionContainer component",
     "// A single chat message bubble",
     CONTAINER + "// A single chat message bubble", 1),
    ("render compaction branch in MessageBubble",
     "  if (msg.role === \"system\") {",
     "  if (msg.role === \"compaction\") {\n    return <CompactionContainer msg={msg} />;\n  }\n\n  if (msg.role === \"system\") {", 1),
    ("restore: fetch /history + /history_ui",
     OLD_FETCH, NEW_FETCH, 1),
    ("restore: compaction + continuation branches",
     OLD_USERIF, NEW_USERIF, 1),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak at {BAK}"); return
        shutil.copy2(BAK, TARGET); print(f"{CHECK} REVERTED {TARGET.name}"); return

    src = TARGET.read_text(); out = src
    for label, old, new, want in EDITS:
        got = out.count(old)
        if got != want:
            print(f"{CROSS} ABORT (nothing written): '{label}' anchor x{got}, expected x{want}"); return
        out = out.replace(old, new, 1)

    added = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print(f"{GLASS} dry-run: 6/6 anchors matched (tsx typecheck via Vite), +{added} lines")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK); TARGET.write_text(out)
    print(f"{CHECK} APPLIED {TARGET.name}: 6 edits, +{added} lines (.bak -> {BAK.name})")

if __name__ == "__main__":
    main()
