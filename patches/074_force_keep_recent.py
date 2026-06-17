#!/usr/bin/env python3
"""074: forced compact-now shrinks keep_recent so there is a foldable region (20k window swallowed the 22.7k session -> no-op). Auto-trigger unchanged."""
import sys, ast, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
TARGET  = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
BAK_DIR = ROOT / "docs/.bak"
BAK     = BAK_DIR / "autopilot_manager.py.pre074.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

OLD = "        keep_head = int(opts.get(\"keep_head_turns\", 2))"
NEW = (
    "        keep_head = int(opts.get(\"keep_head_turns\", 2))\n"
    "        if force:\n"
    "            # compact-now: tighten the keep-recent window so a session\n"
    "            # just over (or under) the soft threshold still has a\n"
    "            # foldable middle - otherwise the 20k window swallows it.\n"
    "            keep_recent = min(keep_recent, 4000)"
)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak at {BAK}"); return
        shutil.copy2(BAK, TARGET); print(f"{CHECK} REVERTED {TARGET.name}"); return

    src = TARGET.read_text()
    got = src.count(OLD)
    if got != 1:
        print(f"{CROSS} ABORT (nothing written): keep_head anchor x{got}, expected x1"); return
    out = src.replace(OLD, NEW, 1)
    try:
        ast.parse(out)
    except SyntaxError as e:
        print(f"{CROSS} ABORT (nothing written): ast.parse: {e}"); return

    if mode == "--dry-run":
        print(f"{GLASS} dry-run: 1 anchor matched, ast.parse OK, +{out.count(chr(10)) - src.count(chr(10))} lines")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK); TARGET.write_text(out)
    print(f"{CHECK} APPLIED {TARGET.name}: 1 edit (.bak -> {BAK.name})")

if __name__ == "__main__":
    main()
