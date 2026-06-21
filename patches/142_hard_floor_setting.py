#!/usr/bin/env python3
"""142: expose hard_context_floor as a setting (type + default + 'Hard floor' slider); backend reads opts.get('hard_context_floor', 28000) since patch 137."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AP = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
BAK_DIR = ROOT / "docs" / ".bak"
BAK = BAK_DIR / "AutopilotPanel.tsx.pre142.bak"
CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(m):
    print(f"{CROSS} ABORT (nothing written): {m}")
    sys.exit(1)

if REV:
    if not BAK.exists():
        abort("no .bak to revert")
    shutil.copy2(BAK, AP)
    print(f"{CHECK} REVERTED {AP.name} from {BAK.name}")
    sys.exit(0)

src = AP.read_text(encoding="utf-8")
if "hard_context_floor" in src:
    abort("already applied")

A1 = "  compact_threshold: number;"
if src.count(A1) != 1: abort(f"E1 type anchor {src.count(A1)}x")
src = src.replace(A1, A1 + "\n  hard_context_floor: number;", 1)

A2 = "  compact_threshold: 24000,"
if src.count(A2) != 1: abort(f"E2 default anchor {src.count(A2)}x")
src = src.replace(A2, A2 + "\n  hard_context_floor: 28000,", 1)

A3 = '          { label: "Compact at", key: "compact_threshold" as const, min: 2000, max: 60000, step: 1000 },'
if src.count(A3) != 1: abort(f"E3 slider anchor {src.count(A3)}x (cat -A)")
src = src.replace(A3, A3 + '\n          { label: "Hard floor", key: "hard_context_floor" as const, min: 8000, max: 60000, step: 1000 },', 1)

if src.count("hard_context_floor") != 3:
    abort(f"expected 3 refs, got {src.count('hard_context_floor')}")

if DRY:
    print(f"{GLASS} DRY RUN OK - +hard_context_floor (type + default 28000 + 'Hard floor' slider)")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(AP, BAK)
AP.write_text(src, encoding="utf-8")
print(f"{CHECK} APPLIED {AP.name}: hard_context_floor now a setting + slider (.bak -> {BAK.name})")
