#!/usr/bin/env python3
"""patch036: (#2) LLMServerTab uses the shared useServerLog buffer + drops its
own poller; (#1) replaces the broken number inputs with a dark NumSpin stepper
(wheel + buttons); (#3) makes the tool-activity expanded header clickable. TSX
(Vite validates). Idempotent. --dry-run / --apply / --revert."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
CHECK = "\u2705"; GLASS = "\U0001f50d"; CROSS = "\u274c"
LLM = ROOT / "frontend/src/components/LLMServerTab.tsx"
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"

NUMSPIN = (
    "function NumSpin({ value, onChange, min, max }: { value: number; onChange: (v: number) => void; min: number; max: number }) {\n"
    "  const ref = useRef<HTMLSpanElement>(null);\n"
    "  const clamp = (v: number) => Math.max(min, Math.min(max, v));\n"
    "  useEffect(() => {\n"
    "    const el = ref.current;\n"
    "    if (!el) return;\n"
    "    const onWheel = (e: WheelEvent) => { e.preventDefault(); onChange(clamp(value + (e.deltaY < 0 ? 1 : -1))); };\n"
    "    el.addEventListener(\"wheel\", onWheel, { passive: false });\n"
    "    return () => el.removeEventListener(\"wheel\", onWheel);\n"
    "  }, [value]);\n"
    "  const btn: React.CSSProperties = {\n"
    "    background: \"var(--surface3, var(--surface2))\", border: \"none\", color: \"var(--text2)\",\n"
    "    cursor: \"pointer\", width: 16, height: 16, fontSize: 11, lineHeight: \"14px\", padding: 0,\n"
    "  };\n"
    "  return (\n"
    "    <span ref={ref} title=\"scroll to adjust\"\n"
    "      style={{ display: \"inline-flex\", alignItems: \"center\", border: \"1px solid var(--border)\",\n"
    "               borderRadius: 3, background: \"var(--surface2, var(--bg))\", overflow: \"hidden\", height: 16 }}>\n"
    "      <button style={btn} onClick={() => onChange(clamp(value - 1))}>-</button>\n"
    "      <span style={{ minWidth: 20, textAlign: \"center\", color: \"var(--text)\", fontSize: 10, fontFamily: \"var(--font-mono)\" }}>{value}</span>\n"
    "      <button style={btn} onClick={() => onChange(clamp(value + 1))}>+</button>\n"
    "    </span>\n"
    "  );\n"
    "}\n\n"
)

EDITS = [
    (LLM,
     'import { usePersistentState } from "@/hooks/usePersistentState";',
     'import { usePersistentState } from "@/hooks/usePersistentState";\nimport { useServerLog } from "@/hooks/useServerLog";',
     'useServerLog', True),
    (LLM,
     "  const [logLines, setLogLines]     = useState<string[]>([]);",
     "  const [logLines, clearLog]        = useServerLog();",
     "const [logLines, clearLog]", True),
    (LLM,
     "  useEffect(() => {\n"
     "    if (!isRunning) return;\n"
     "    const id = setInterval(async () => {\n"
     "      const data = await fetch(\"/api/llm/server/logs\").then(r => r.json()).catch(() => null);\n"
     "      if (data?.lines?.length) setLogLines(l => [...l, ...data.lines].slice(-2000));\n"
     "    }, 400);\n"
     "    return () => clearInterval(id);\n"
     "  }, [isRunning]);",
     "", "setLogLines(l => [...l", False),
    (LLM,
     "      <ServerLog lines={logLines} onClear={() => setLogLines([])} height={logHeight} />",
     "      <ServerLog lines={logLines} onClear={clearLog} height={logHeight} />",
     "onClear={clearLog}", True),
    (LLM,
     "function ServerLog({ lines, onClear, height }: { lines: string[]; onClear: () => void; height: number }) {",
     NUMSPIN + "function ServerLog({ lines, onClear, height }: { lines: string[]; onClear: () => void; height: number }) {",
     "function NumSpin", True),
    (LLM,
     '        <label style={{ display: "flex", alignItems: "center", gap: 3 }}>rows\n'
     '          <input type="number" min={3} max={40} value={apLogRows}\n'
     '            onChange={e => setApLogRows(Math.max(3, Math.min(40, parseInt(e.target.value, 10) || 8)))}\n'
     '            style={{ width: 40 }} /></label>\n'
     '        <label style={{ display: "flex", alignItems: "center", gap: 3 }}>font\n'
     '          <input type="number" min={7} max={16} value={apLogFont}\n'
     '            onChange={e => setApLogFont(Math.max(7, Math.min(16, parseInt(e.target.value, 10) || 9)))}\n'
     '            style={{ width: 40 }} /></label>',
     '        <label style={{ display: "flex", alignItems: "center", gap: 4 }}>rows\n'
     '          <NumSpin value={apLogRows} min={3} max={40} onChange={setApLogRows} /></label>\n'
     '        <label style={{ display: "flex", alignItems: "center", gap: 4 }}>font\n'
     '          <NumSpin value={apLogFont} min={7} max={16} onChange={setApLogFont} /></label>',
     '<NumSpin value={apLogRows}', True),
    (PANEL,
     '      <div className="ap-activity-header">\n'
     '        <span className="ap-activity-title">Tool Activity</span>\n'
     '        <span className="ap-activity-count">{activities.length}</span>\n'
     '        <button className="ap-activity-collapse" onClick={() => setExpanded(false)}>\n'
     '          <ChevronDown size={10} />\n'
     '        </button>\n'
     '      </div>',
     '      <div className="ap-activity-header" onClick={() => setExpanded(false)} style={{ cursor: "pointer" }}>\n'
     '        <span className="ap-activity-title">Tool Activity</span>\n'
     '        <span className="ap-activity-count">{activities.length}</span>\n'
     '        <button className="ap-activity-collapse" onClick={(e) => { e.stopPropagation(); setExpanded(false); }}>\n'
     '          <ChevronDown size={10} />\n'
     '        </button>\n'
     '      </div>',
     'ap-activity-header" onClick', True),
]


def main():
    mode = "dry" if "--dry-run" in sys.argv else ("revert" if "--revert" in sys.argv else "apply")
    paths = []
    for p, *_ in EDITS:
        if p not in paths: paths.append(p)
    if mode == "revert":
        n = 0
        for p in paths:
            bak = BAK / (p.name + ".pre036.bak")
            if bak.exists():
                p.write_text(bak.read_text()); print(f"   {p.name} <- {bak.name}"); n += 1
        print(f"{CHECK} REVERTED ({n} file(s))"); return
    srcs = {}
    for p in paths:
        if not p.exists():
            print(f"{CROSS} ABORT (nothing written): missing {p}"); sys.exit(1)
        srcs[p] = p.read_text()
    news = dict(srcs); actions = []
    for path, anchor, repl, marker, is_add in EDITS:
        cur = news[path]
        if is_add and marker in cur:
            actions.append((path.name, "skip(present)", marker)); continue
        if (not is_add) and marker not in cur:
            actions.append((path.name, "skip(done)", marker)); continue
        c = cur.count(anchor)
        if c != 1:
            print(f"{CROSS} ABORT (nothing written): {path.name} anchor count={c} (want 1) for `{marker}`"); sys.exit(1)
        news[path] = cur.replace(anchor, repl, 1)
        actions.append((path.name, "edit", marker))
    changed = [p for p in paths if news[p] != srcs[p]]
    if mode == "dry":
        for a in actions: print(f"   {a[0]}: {a[1]} :: {a[2]}")
        print(f"{GLASS} DRY RUN OK ({len(changed)} file(s) would change; Vite validates TSX)"); return
    if not changed:
        for a in actions: print(f"   {a[0]}: {a[1]} :: {a[2]}")
        print(f"{CHECK} no changes (idempotent)"); return
    BAK.mkdir(parents=True, exist_ok=True)
    for p in changed:
        (BAK / (p.name + ".pre036.bak")).write_text(srcs[p]); p.write_text(news[p])
    for a in actions: print(f"   {a[0]}: {a[1]} :: {a[2]}")
    print(f"{CHECK} APPLIED ({len(changed)} file(s); .bak in docs/.bak/)")


if __name__ == "__main__":
    main()
