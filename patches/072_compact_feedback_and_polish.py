#!/usr/bin/env python3
"""072: /compact returns compacted bool; CompactButton feedback (spinner/check/no-op tooltip) + ChevronsDown glyph + gauge spacing. Multi-file."""
import sys, ast, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
BAK_DIR = ROOT / "docs/.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

ROUTER = ROOT / "apps/rldeck/api/routers/autopilot.py"
PANEL  = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"

COMPACT_BUTTON = '''function CompactButton({ onCompacted }: { onCompacted: () => void }) {
  const [busy, setBusy] = useState(false);
  const [flash, setFlash] = useState<null | "done" | "none">(null);
  const click = () => {
    setBusy(true); setFlash(null);
    fetch(`${AP_BASE}/compact`, { method: "POST" })
      .then(r => r.json())
      .then(d => { setFlash(d.compacted ? "done" : "none"); onCompacted(); })
      .catch(() => setFlash("none"))
      .finally(() => { setBusy(false); window.setTimeout(() => setFlash(null), 2000); });
  };
  const title = busy ? "Compacting..." : flash === "done" ? "Compacted" : flash === "none" ? "Nothing to compact yet (under fold threshold)" : "Compact context now";
  return (
    <button className="ap-session-btn" title={title} disabled={busy} onClick={click} style={{ marginLeft: 4 }}>
      {busy ? <span className="ap-send-spinner">\u27f3</span> : flash === "done" ? <Check size={11} /> : "\u2913"}
    </button>
  );
}

'''

BUTTON_OLD = (
    '        <button className="ap-session-btn" title="Compact context now"\n'
    '          onClick={() => { fetch(`${AP_BASE}/compact`, { method: "POST" }).then(() => { setTokenRefresh(n => n + 1); window.dispatchEvent(new Event("autopilot-activity")); }).catch(() => {}); }}>\u21ca</button>'
)
BUTTON_NEW = (
    '        <CompactButton onCompacted={() => { setTokenRefresh(n => n + 1); window.dispatchEvent(new Event("autopilot-activity")); }} />'
)

FILES = [
    (ROUTER, BAK_DIR / "autopilot.py.pre072.bak", True, [
        ("/compact returns compacted bool",
         '    await manager.maybe_compact_history(connector, None)\n    return {"ok": True}',
         '    compacted = await manager.maybe_compact_history(connector, None)\n    return {"ok": True, "compacted": bool(compacted)}', 1),
    ]),
    (PANEL, BAK_DIR / "AutopilotPanel.tsx.pre072.bak", False, [
        ("insert CompactButton component",
         "// Inline tool call frame in conversation",
         COMPACT_BUTTON + "// Inline tool call frame in conversation", 1),
        ("swap inline button -> CompactButton",
         BUTTON_OLD, BUTTON_NEW, 1),
        ("add gauge left spacing",
         'background: "rgba(255,255,255,0.08)", flexShrink: 0 }}>',
         'background: "rgba(255,255,255,0.08)", flexShrink: 0, marginLeft: 8 }}>', 1),
    ]),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        for target, bak, _is_py, _edits in FILES:
            if bak.exists():
                shutil.copy2(bak, target); print(f"{CHECK} REVERTED {target.name}")
            else:
                print(f"{CROSS} no .bak for {target.name}")
        return

    staged = []
    for target, bak, is_py, edits in FILES:
        src = target.read_text(); out = src
        for label, old, new, want in edits:
            got = out.count(old)
            if got != want:
                print(f"{CROSS} ABORT (nothing written): [{target.name}] '{label}' x{got}, expected x{want}"); return
            out = out.replace(old, new, 1)
        if is_py:
            try: ast.parse(out)
            except SyntaxError as e:
                print(f"{CROSS} ABORT (nothing written): [{target.name}] ast.parse: {e}"); return
        staged.append((target, bak, src, out, len(edits)))

    if mode == "--dry-run":
        for target, _bak, src, out, n in staged:
            print(f"{GLASS} [{target.name}] {n} anchors matched, +{out.count(chr(10)) - src.count(chr(10))} lines")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    for target, bak, _src, out, n in staged:
        shutil.copy2(target, bak); target.write_text(out)
        print(f"{CHECK} APPLIED {target.name}: {n} edits (.bak -> {bak.name})")

if __name__ == "__main__":
    main()
