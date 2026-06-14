#!/usr/bin/env python3
"""patch033 (frontend): (A) add a 'Compact at (tok)' threshold slider to the
autopilot chat settings (rides inference_options -> 031b maybe_compact_history).
(B) remove the inert 'Auto-enable with server' switch + its effect/field/default.
TSX: validated by Vite HMR post-apply (no ast). Idempotent. --dry-run / --apply
/ --revert."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
CHECK = "\u2705"; GLASS = "\U0001f50d"; CROSS = "\u274c"
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"

# (anchor, replacement, marker, is_add)
EDITS = [
    ("  include_thinking: boolean;\n}",
     "  include_thinking: boolean;\n  compact_threshold: number;\n}",
     "compact_threshold: number;", True),
    ("  input_rows: 2, include_tools: true, include_thinking: true,",
     "  input_rows: 2, include_tools: true, include_thinking: true,\n  compact_threshold: 24000,",
     "compact_threshold: 24000", True),
    ('          { label: "Input Rows",  key: "input_rows"  as const, min: 1,   max: 15,    step: 1    },',
     '          { label: "Input Rows",  key: "input_rows"  as const, min: 1,   max: 15,    step: 1    },\n'
     '          { label: "Compact at (tok)", key: "compact_threshold" as const, min: 2000, max: 60000, step: 1000 },',
     '"compact_threshold" as const', True),
    ("  autoEnable:   boolean;   // auto-enable autopilot when server comes online\n",
     "", "autoEnable:   boolean;", False),
    ("  autoEnable:    false,\n", "", "autoEnable:    false,", False),
    ('        <div className="ap-inference-row">\n'
     '          <span className="ap-inference-label" title="Automatically enable autopilot when the LLM server comes online">\n'
     '            Auto-enable with server\n'
     '          </span>\n'
     '          <button\n'
     '            className={cn("toggle-switch", (opts as any).autoEnable_setting && "toggle-switch--on")}\n'
     '            style={{ transform: "scale(0.85)", transformOrigin: "right" }}\n'
     '            onClick={() => onChange({ autoEnable_setting: !(opts as any).autoEnable_setting } as any)}\n'
     '          >\n'
     '            <span className="toggle-knob" />\n'
     '          </button>\n'
     '        </div>\n',
     "", "autoEnable_setting", False),
    ('  const prevServerOnline = useRef(false);\n'
     '  useEffect(() => {\n'
     '    if (!soundSettings.autoEnable) return;\n'
     '    const check = async () => {\n'
     '      try {\n'
     '        const d = await fetch("/api/llm/server/status").then(r => r.json());\n'
     '        if (d.running && !prevServerOnline.current && !enabled) {\n'
     '          setEnabled(true);\n'
     '        }\n'
     '        prevServerOnline.current = !!d.running;\n'
     '      } catch {}\n'
     '    };\n'
     '    check();\n'
     '    const id = setInterval(check, 5000);\n'
     '    return () => clearInterval(id);\n'
     '  }, [soundSettings.autoEnable, enabled]);\n',
     "", "prevServerOnline", False),
]


def main():
    mode = "dry" if "--dry-run" in sys.argv else ("revert" if "--revert" in sys.argv else "apply")
    if not PANEL.exists():
        print(f"{CROSS} ABORT: missing {PANEL}"); sys.exit(1)

    if mode == "revert":
        bak = BAK / (PANEL.name + ".pre033.bak")
        if bak.exists():
            PANEL.write_text(bak.read_text())
            print(f"{CHECK} REVERTED ({PANEL.name} <- {bak.name})")
        else:
            print(f"{CROSS} no backup {bak.name}")
        return

    src = PANEL.read_text()
    new = src
    actions = []
    for anchor, repl, marker, is_add in EDITS:
        if is_add and marker in new:
            actions.append(("skip(add present)", marker)); continue
        if (not is_add) and marker not in new:
            actions.append(("skip(remove done)", marker)); continue
        n = new.count(anchor)
        if n != 1:
            print(f"{CROSS} ABORT (nothing written): anchor count={n} (want 1) for `{marker}`")
            sys.exit(1)
        new = new.replace(anchor, repl, 1)
        actions.append(("add" if is_add else "remove", marker))

    delta = new.count("\n") - src.count("\n")
    if new == src:
        print(f"{CHECK} no changes (all idempotent-skipped)")
        for a, m in actions: print(f"   {a}: {m}")
        return
    if mode == "dry":
        for a, m in actions: print(f"   {a}: {m}")
        print(f"{GLASS} DRY RUN OK ({PANEL.name} net {delta:+d} lines; Vite validates TSX post-apply)")
        return

    BAK.mkdir(parents=True, exist_ok=True)
    (BAK / (PANEL.name + ".pre033.bak")).write_text(src)
    PANEL.write_text(new)
    for a, m in actions: print(f"   {a}: {m}")
    print(f"{CHECK} APPLIED ({PANEL.name} net {delta:+d} lines; .bak in docs/.bak/; Vite HMR reloads)")


if __name__ == "__main__":
    main()
