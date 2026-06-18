#!/usr/bin/env python3
"""085: find_cut_point fallback snaps BACK to a turn start (whole-turn folds); retire forced keep_recent=4000."""
import sys, ast, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"

F1 = ROOT / "apps/rldeck/api/services/autopilot/context/compaction.py"
OLD1 = "\n".join([
    "            else:",
    "                cut = i",
    "            break",
])
NEW1 = "\n".join([
    "            else:",
    "                cut = i",
    "                # 085: no forward UserMessage -> snap BACK to this turn's start",
    "                for k in range(i, head_floor - 1, -1):",
    "                    if isinstance(messages[k], UserMessage):",
    "                        cut = k",
    "                        break",
    "            break",
])

F2 = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
OLD2 = "keep_recent = min(keep_recent, 4000)"
NEW2 = "keep_recent = 0  # 085: force folds maximally; find_cut_point keeps >=1 complete turn"

EDITS = [(F1, OLD1, NEW1), (F2, OLD2, NEW2)]

def validate():
    for f, old, new in EDITS:
        src = f.read_text()
        n = src.count(old)
        if n != 1:
            print(f"\u274c ABORT (nothing written): {f.name} anchor matched {n}x (expected 1)")
            sys.exit(1)
        ast.parse(src.replace(old, new, 1))

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        n = 0
        for f, _, _ in EDITS:
            b = BAK / (f.name + ".pre085.bak")
            if b.exists():
                shutil.copy2(b, f); n += 1
        print(f"\u2705 REVERTED: restored {n} file(s) from docs/.bak/")
        return
    validate()
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 2 files, 2 anchors matched (1 each), ast.parse clean")
        return
    BAK.mkdir(parents=True, exist_ok=True)
    for f, old, new in EDITS:
        shutil.copy2(f, BAK / (f.name + ".pre085.bak"))
        f.write_text(f.read_text().replace(old, new, 1))
        print(f"\u2705 APPLIED: {f.name} <- 1 anchor replaced (.bak saved)")

main()
