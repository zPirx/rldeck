#!/usr/bin/env python3
"""137: pre-call hard guard - force a keep-from-bypassed reclaiming fold above an empirical VRAM-safe floor (n_ctx is NOT the limit; server OOMs ~33k)."""
import sys, ast, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "apps" / "rldeck" / "api" / "services" / "autopilot_manager.py"
BAK_DIR = ROOT / "docs" / ".bak"
BAK = BAK_DIR / "autopilot_manager.py.pre137.bak"

CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(m):
    print(f"{CROSS} ABORT (nothing written): {m}")
    sys.exit(1)

if REV:
    if not BAK.exists():
        abort("no .bak to revert")
    shutil.copy2(BAK, TARGET)
    print(f"{CHECK} REVERTED {TARGET.name} from {BAK.name}")
    sys.exit(0)

src = TARGET.read_text(encoding="utf-8")

A1 = '        keep_head = int(opts.get("keep_head_turns", 2))'
A2 = "        if not force and current <= threshold:"
A3 = "            choose_keep_from=(_choose_keep_from if opts.get(\"agent_keep_from\", True) else None))"

for nm, a in (("keep_head read", A1), ("early-return", A2), ("keep_from arg", A3)):
    c = src.count(a)
    if c != 1:
        abort(f"anchor '{nm}' found {c}x (want 1)")

if "hard_context_floor" in src:
    abort("already applied (hard_context_floor present)")

N1 = A1 + '\n        hard_floor = int(opts.get("hard_context_floor", 28000))  # 137: empirical VRAM-safe ceiling (OOM ~33k) - well below n_ctx 65536'

N2 = ('        if not force and current > hard_floor:  # 137: hard guard - escalate to a keep-from-bypassed reclaiming fold\n'
      '            force = True\n'
      '            keep_recent = 0\n'
      '            logger.warning("[autopilot] current=%d over hard floor %d -> forcing reclaiming fold", current, hard_floor)\n'
      + A2)

N3 = "            choose_keep_from=(_choose_keep_from if (opts.get(\"agent_keep_from\", True) and not force) else None))"

patched = src.replace(A1, N1, 1).replace(A2, N2, 1).replace(A3, N3, 1)

try:
    ast.parse(patched)
except SyntaxError as e:
    abort(f"ast.parse failed: {e}")

if patched.count("hard_context_floor") != 1:
    abort("hard_context_floor count != 1")
if patched.count("and not force) else None))") != 1:
    abort("keep-from bypass not applied")
if patched.count("over hard floor") != 1:
    abort("escalation log not inserted")

if DRY:
    print(f"{GLASS} DRY RUN OK - 3 anchors matched 1x; ast.parse clean; "
          f"+hard_context_floor=28000, +escalation force-fold, +force-bypasses-keep-from")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(TARGET, BAK)
TARGET.write_text(patched, encoding="utf-8")
print(f"{CHECK} APPLIED {TARGET.name}: hard-floor guard (28000) + keep-from-bypass-under-force "
      f"(.bak -> {BAK.name})")
