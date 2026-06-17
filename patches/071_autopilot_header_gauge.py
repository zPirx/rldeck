#!/usr/bin/env python3
"""071: autopilot-header BudgetGauge (used/n_ctx + threshold tick) + compact-now button -> POST /compact. Gotcha: tsx, defer typecheck to Vite/tsc."""
import sys, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
TARGET  = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK_DIR = ROOT / "docs/.bak"
BAK     = BAK_DIR / "AutopilotPanel.tsx.pre071.bak"

CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

BUDGET_GAUGE = '''function BudgetGauge({ refreshKey }: { refreshKey: number }) {
  const [used, setUsed] = useState(0);
  const [nctx, setNctx] = useState(0);
  const [threshold, setThreshold] = useState(24000);
  useEffect(() => {
    const load = () => {
      fetch(`${AP_BASE}/context`).then(r => r.json()).then(d => setUsed(Number(d.tokens?.total) || 0)).catch(() => {});
      fetch(`/api/llm/server/props`).then(r => r.json()).then(d => setNctx(Number(d.n_ctx) || 0)).catch(() => setNctx(0));
      try { const _inf = JSON.parse(localStorage.getItem("rldeck_ap_inference") || "{}"); setThreshold(Number(_inf.compact_threshold) || 24000); } catch {}
    };
    load();
    const _id = window.setInterval(load, 5000);
    return () => window.clearInterval(_id);
  }, [refreshKey]);
  if (!nctx) return null;
  const frac = Math.min(1, used / nctx);
  const tickPct = Math.min(100, (threshold / nctx) * 100);
  const color = frac > 0.9 ? "var(--danger, #e5484d)" : frac > threshold / nctx ? "#e0a13a" : "#3fb950";
  return (
    <div title={`${used.toLocaleString()} / ${nctx.toLocaleString()} tokens (${Math.round(frac * 100)}% of max) | compaction @ ${threshold.toLocaleString()}`}
         style={{ position: "relative", width: 64, height: 6, borderRadius: 3, background: "rgba(255,255,255,0.08)", flexShrink: 0 }}>
      <div style={{ height: "100%", width: `${frac * 100}%`, background: color, borderRadius: 3 }} />
      <div style={{ position: "absolute", top: 0, bottom: 0, width: 2, left: `${tickPct}%`, background: "#e0a13a" }} />
    </div>
  );
}

'''

SESSION_BAR_NEW = (
    '<TokenCounter refreshKey={tokenRefresh} />\n'
    '        <BudgetGauge refreshKey={tokenRefresh} />\n'
    '        <button className="ap-session-btn" title="Compact context now"\n'
    '          onClick={() => { fetch(`${AP_BASE}/compact`, { method: "POST" }).then(() => { setTokenRefresh(n => n + 1); window.dispatchEvent(new Event("autopilot-activity")); }).catch(() => {}); }}>\u21ca</button>'
)

EDITS = [
    ("insert BudgetGauge component",
     "// Inline tool call frame in conversation",
     BUDGET_GAUGE + "// Inline tool call frame in conversation", 1),
    ("wire gauge + compact-now button into session bar",
     "<TokenCounter refreshKey={tokenRefresh} />",
     SESSION_BAR_NEW, 1),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak at {BAK}"); return
        shutil.copy2(BAK, TARGET)
        print(f"{CHECK} REVERTED {TARGET.name} from {BAK.name}"); return

    src = TARGET.read_text()
    out = src
    for label, old, new, want in EDITS:
        got = out.count(old)
        if got != want:
            print(f"{CROSS} ABORT (nothing written): '{label}' anchor x{got}, expected x{want}"); return
        out = out.replace(old, new, 1)

    added = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print(f"{GLASS} dry-run: 2/2 anchors matched (tsx typecheck deferred to Vite), +{added} lines")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK)
    TARGET.write_text(out)
    print(f"{CHECK} APPLIED {TARGET.name}: 2 edits, +{added} lines (.bak -> {BAK.name})")

if __name__ == "__main__":
    main()
