#!/usr/bin/env python3
"""073: compact-now forces a fold (force param bypasses the soft threshold); auto-trigger unchanged. Multi-file."""
import sys, ast, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
BAK_DIR = ROOT / "docs/.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

MANAGER = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
ROUTER  = ROOT / "apps/rldeck/api/routers/autopilot.py"
PANEL   = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"

FILES = [
    (MANAGER, BAK_DIR / "autopilot_manager.py.pre073.bak", True, [
        ("add force param to maybe_compact_history",
         "    async def maybe_compact_history(self, connector, options=None):",
         "    async def maybe_compact_history(self, connector, options=None, force=False):", 1),
        ("bypass soft threshold when forced",
         "        if current <= threshold:\n            return False",
         "        if not force and current <= threshold:\n            return False", 1),
    ]),
    (ROUTER, BAK_DIR / "autopilot.py.pre073.bak", True, [
        ("compact-now forces the fold",
         "    compacted = await manager.maybe_compact_history(connector, None)",
         "    compacted = await manager.maybe_compact_history(connector, None, force=True)", 1),
    ]),
    (PANEL, BAK_DIR / "AutopilotPanel.tsx.pre073.bak", False, [
        ("reword no-op tooltip (threshold no longer the reason)",
         '"Nothing to compact yet (under fold threshold)"',
         '"Already compact - nothing to fold"', 1),
    ]),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        for target, bak, _p, _e in FILES:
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
