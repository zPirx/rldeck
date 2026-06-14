#!/usr/bin/env python3
"""patch034 (C): surface system messages. Backend emits an SSE `system` event
after a fold; frontend adds a system render branch, a `case "system"` dispatch,
and a welcome message on empty-history mount. Idempotent. --dry-run / --apply
/ --revert. .py ast-checked; .tsx validated by Vite."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
CHECK = "\u2705"; GLASS = "\U0001f50d"; CROSS = "\u274c"

ROUTER = ROOT / "apps/rldeck/api/routers/autopilot.py"
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"

EDITS = [
    (ROUTER,
     "            if await manager.maybe_compact_history(connector, opts):\n"
     "                history = manager.get_history()\n",
     "            if await manager.maybe_compact_history(connector, opts):\n"
     "                history = manager.get_history()\n"
     "                yield _sse(\"system\", {\"content\": \"Context compacted - older turns summarized to free space.\"})\n",
     'yield _sse("system"', True),
    (PANEL,
     "  const isUser      = msg.role === \"user\";",
     "  if (msg.role === \"system\") {\n"
     "    return (\n"
     "      <div className=\"ap-msg ap-msg--system\"\n"
     "           style={{ fontSize: 9, color: \"var(--text3)\", fontFamily: \"var(--font-mono)\", padding: \"2px 10px\", opacity: 0.85 }}>\n"
     "        {msg.content}\n"
     "      </div>\n"
     "    );\n"
     "  }\n"
     "\n"
     "  const isUser      = msg.role === \"user\";",
     "ap-msg--system", True),
    (PANEL,
     "      case \"error\": {",
     "      case \"system\": {\n"
     "        setMessages(prev => [...prev, { id: uid(), role: \"system\" as MsgRole, content: data.content || \"\" }]);\n"
     "        break;\n"
     "      }\n"
     "\n"
     "      case \"error\": {",
     'case "system": {', True),
    (PANEL,
     "        if (hist.length) setMessages(hist);",
     "        if (hist.length) setMessages(hist);\n"
     "        else setMessages([{ id: uid(), role: \"system\", content: \"Connected - autopilot ready.\" }]);",
     "Connected - autopilot ready", True),
]


def main():
    mode = "dry" if "--dry-run" in sys.argv else ("revert" if "--revert" in sys.argv else "apply")
    paths = []
    for p, *_ in EDITS:
        if p not in paths: paths.append(p)

    if mode == "revert":
        n = 0
        for p in paths:
            bak = BAK / (p.name + ".pre034.bak")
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

    for p in paths:
        if p.suffix == ".py" and news[p] != srcs[p]:
            try: ast.parse(news[p])
            except SyntaxError as e:
                print(f"{CROSS} ABORT (nothing written): {p.name} ast.parse -> {e}"); sys.exit(1)

    changed = [p for p in paths if news[p] != srcs[p]]
    if mode == "dry":
        for a in actions: print(f"   {a[0]}: {a[1]} :: {a[2]}")
        print(f"{GLASS} DRY RUN OK ({len(changed)} file(s) would change; .py ast-checked, .tsx by Vite)")
        return
    if not changed:
        for a in actions: print(f"   {a[0]}: {a[1]} :: {a[2]}")
        print(f"{CHECK} no changes (idempotent)"); return

    BAK.mkdir(parents=True, exist_ok=True)
    for p in changed:
        (BAK / (p.name + ".pre034.bak")).write_text(srcs[p])
        p.write_text(news[p])
    for a in actions: print(f"   {a[0]}: {a[1]} :: {a[2]}")
    print(f"{CHECK} APPLIED ({len(changed)} file(s); .bak in docs/.bak/)")


if __name__ == "__main__":
    main()
