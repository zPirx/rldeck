#!/usr/bin/env python3
"""080: redesign CompactionContainer - sticky header (fold anytime) + sticky bottom button + markdown + full-width button + token-delta header; drop greyout + garbage title; fix bare-JSX unicode."""
import sys, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
TARGET  = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK_DIR = ROOT / "docs/.bak"
BAK     = BAK_DIR / "AutopilotPanel.tsx.pre080.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

IFACE_OLD = "  coversTo?:   number;      // compaction: folded seq range end"
IFACE_NEW = (
    "  coversTo?:   number;      // compaction: folded seq range end\n"
    "  summaryTokens?: number;\n"
    "  foldedTokens?:  number;"
)

PUSH_OLD = (
    '            hist.push({ id: `h${i++}`, role: "compaction", content: _c.content ?? "",\n'
    '              coversFrom: _c.covers_from_seq, coversTo: _c.covers_to_seq });'
)
PUSH_NEW = (
    '            hist.push({ id: `h${i++}`, role: "compaction", content: _c.content ?? "",\n'
    '              coversFrom: _c.covers_from_seq, coversTo: _c.covers_to_seq,\n'
    '              summaryTokens: _c.summary_tokens, foldedTokens: _c.folded_tokens });'
)

OLD_CONTAINER = '''function CompactionContainer({ msg }: { msg: Message }) {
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

NEW_CONTAINER = '''function CompactionContainer({ msg }: { msg: Message }) {
  const [open, setOpen] = useState(false);
  const [folded, setFolded] = useState<{ seq: number; role: string; content: string }[] | null>(null);
  const [loading, setLoading] = useState(false);
  const fmtK = (n?: number) => n == null ? "?" : n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1) + "k" : String(n);
  const showOriginal = () => {
    if (folded) { setFolded(null); return; }
    setLoading(true);
    fetch(`${AP_BASE}/folded_range?from_seq=${msg.coversFrom}&to_seq=${msg.coversTo}`)
      .then(r => r.json()).then(d => setFolded(d.items ?? [])).catch(() => setFolded([])).finally(() => setLoading(false));
  };
  const summaryHtml = React.useMemo(() => {
    try { if (typeof marked !== "undefined") return { __html: marked.parse(msg.content || "") }; } catch {}
    return null;
  }, [msg.content]);
  return (
    <div className="ap-msg" style={{ padding: "2px 10px" }}>
      <div style={{ border: "1px solid var(--accent)", borderRadius: 8, overflow: "hidden", fontSize: 12, background: "rgba(255,255,255,0.02)" }}>
        <div onClick={() => setOpen(o => !o)}
             style={{ position: "sticky", top: 0, zIndex: 3, cursor: "pointer", userSelect: "none",
                      display: "flex", alignItems: "center", gap: 8, padding: "6px 10px",
                      background: "var(--bg2, #15171a)", color: "var(--accent)", borderBottom: open ? "1px solid rgba(255,255,255,0.08)" : "none" }}>
          <span style={{ width: 10 }}>{open ? "\\u25be" : "\\u25b8"}</span>
          <span style={{ fontWeight: 600 }}>Compacted</span>
          <span style={{ opacity: 0.6 }}>seq {msg.coversFrom}{"\\u2013"}{msg.coversTo}</span>
          <span style={{ marginLeft: "auto", opacity: 0.85 }}>{fmtK(msg.foldedTokens)} {"\\u2192"} {fmtK(msg.summaryTokens)} tok</span>
        </div>
        {open && (
          <div style={{ maxHeight: 340, overflowY: "auto", position: "relative" }}>
            {summaryHtml
              ? <div className="ap-markdown" style={{ padding: "8px 12px" }} dangerouslySetInnerHTML={summaryHtml} />
              : <div style={{ padding: "8px 12px", whiteSpace: "pre-wrap" }}>{msg.content}</div>}
            {folded && folded.map((t, k) => (
              <div key={k} style={{ margin: "4px 12px", paddingLeft: 8, borderLeft: "2px solid rgba(255,255,255,0.12)", opacity: 0.75 }}>
                <span style={{ color: "var(--accent)" }}>{t.role}</span>: {t.content}
              </div>
            ))}
            <div style={{ position: "sticky", bottom: 0, background: "var(--bg2, #15171a)", padding: "6px 10px", borderTop: "1px solid rgba(255,255,255,0.1)" }}>
              <button onClick={showOriginal} className="ap-session-btn" style={{ width: "100%", whiteSpace: "nowrap", fontSize: 11 }}>
                {loading ? "loading\\u2026" : folded ? "hide original turns" : `show original (seq ${msg.coversFrom}\\u2013${msg.coversTo})`}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

'''

EDITS = [
    ("add token fields to Message", IFACE_OLD, IFACE_NEW, 1),
    ("map token fields in restore push", PUSH_OLD, PUSH_NEW, 1),
    ("redesign CompactionContainer", OLD_CONTAINER, NEW_CONTAINER, 1),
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
        print(f"{GLASS} dry-run: 3/3 anchors matched (tsx via Vite), +{added} lines")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK); TARGET.write_text(out)
    print(f"{CHECK} APPLIED {TARGET.name}: 3 edits, +{added} lines (.bak -> {BAK.name})")

if __name__ == "__main__":
    main()
