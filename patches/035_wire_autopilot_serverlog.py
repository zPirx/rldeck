#!/usr/bin/env python3
"""patch035: wire AutopilotServerLog into the panel (import + mount below
ToolActivityPanel) and add its rows/font controls to LLMServerTab (shared
persisted keys). TSX validated by Vite. Idempotent. --dry-run/--apply/--revert."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
CHECK = "\u2705"; GLASS = "\U0001f50d"; CROSS = "\u274c"

PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
LLM   = ROOT / "frontend/src/components/LLMServerTab.tsx"

EDITS = [
    (PANEL,
     'import { Tooltip } from "../Tooltip";',
     'import { Tooltip } from "../Tooltip";\nimport { AutopilotServerLog } from "./AutopilotServerLog";',
     'import { AutopilotServerLog }', True),
    (PANEL,
     "      <ToolActivityPanel activities={activities} liveActivity={liveActivity} />",
     "      <ToolActivityPanel activities={activities} liveActivity={liveActivity} />\n"
     "      <AutopilotServerLog />",
     "<AutopilotServerLog ", True),
    (LLM,
     '  const [lastModelName, setLastModelName] = usePersistentState("rldeck_llm_model", "");',
     '  const [lastModelName, setLastModelName] = usePersistentState("rldeck_llm_model", "");\n'
     '  const [apLogRows, setApLogRows] = usePersistentState("rldeck_serverlog_rows", 8);\n'
     '  const [apLogFont, setApLogFont] = usePersistentState("rldeck_serverlog_font", 9);',
     "rldeck_serverlog_rows", True),
    (LLM,
     "      <ServerLog lines={logLines} onClear={() => setLogLines([])} height={logHeight} />",
     "      <div style={{ display: \"flex\", alignItems: \"center\", gap: 10, padding: \"2px 8px\", fontSize: 9, color: \"var(--text3)\", fontFamily: \"var(--font-mono)\" }}>\n"
     "        <span>Autopilot log strip:</span>\n"
     "        <label style={{ display: \"flex\", alignItems: \"center\", gap: 3 }}>rows\n"
     "          <input type=\"number\" min={3} max={40} value={apLogRows}\n"
     "            onChange={e => setApLogRows(Math.max(3, Math.min(40, parseInt(e.target.value, 10) || 8)))}\n"
     "            style={{ width: 40 }} /></label>\n"
     "        <label style={{ display: \"flex\", alignItems: \"center\", gap: 3 }}>font\n"
     "          <input type=\"number\" min={7} max={16} value={apLogFont}\n"
     "            onChange={e => setApLogFont(Math.max(7, Math.min(16, parseInt(e.target.value, 10) || 9)))}\n"
     "            style={{ width: 40 }} /></label>\n"
     "      </div>\n"
     "      <ServerLog lines={logLines} onClear={() => setLogLines([])} height={logHeight} />",
     "Autopilot log strip", True),
]


def main():
    mode = "dry" if "--dry-run" in sys.argv else ("revert" if "--revert" in sys.argv else "apply")
    paths = []
    for p, *_ in EDITS:
        if p not in paths: paths.append(p)

    if mode == "revert":
        n = 0
        for p in paths:
            bak = BAK / (p.name + ".pre035.bak")
            if bak.exists():
                p.write_text(bak.read_text()); print(f"   {p.name} <- {bak.name}"); n += 1
        print(f"{CHECK} REVERTED ({n} file(s))"); return

    srcs = {}
    for p in paths:
        if not p.exists():
            print(f"{CROSS} ABORT (nothing written): missing {p}"); sys.exit(1)
        srcs[p] = p.read_text()
    news = dict(srcs)
    actions = []
    for path, anchor, repl, marker, is_add in EDITS:
        cur = news[path]
        if is_add and marker in cur:
            actions.append((path.name, "skip(present)", marker)); continue
        c = cur.count(anchor)
        if c != 1:
            print(f"{CROSS} ABORT (nothing written): {path.name} anchor count={c} (want 1) for `{marker}`"); sys.exit(1)
        news[path] = cur.replace(anchor, repl, 1)
        actions.append((path.name, "edit", marker))

    changed = [p for p in paths if news[p] != srcs[p]]
    if mode == "dry":
        for a in actions: print(f"   {a[0]}: {a[1]} :: {a[2]}")
        print(f"{GLASS} DRY RUN OK ({len(changed)} file(s) would change; Vite validates TSX)")
        return
    if not changed:
        for a in actions: print(f"   {a[0]}: {a[1]} :: {a[2]}")
        print(f"{CHECK} no changes (idempotent)"); return

    BAK.mkdir(parents=True, exist_ok=True)
    for p in changed:
        (BAK / (p.name + ".pre035.bak")).write_text(srcs[p])
        p.write_text(news[p])
    for a in actions: print(f"   {a[0]}: {a[1]} :: {a[2]}")
    print(f"{CHECK} APPLIED ({len(changed)} file(s); .bak in docs/.bak/; Vite HMR reloads)")


if __name__ == "__main__":
    main()
