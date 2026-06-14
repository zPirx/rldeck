#!/usr/bin/env python3
"""Patch 022: add GET /api/autopilot/history so the frontend can restore chat on refresh."""
import sys, ast
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TGT  = ROOT / "apps" / "rldeck" / "api" / "routers" / "autopilot.py"
BAK  = ROOT / "docs" / ".bak" / "autopilot.py.pre022.bak"
CHK="\u2713"; DRY="--dry-run" in sys.argv; REV="--revert" in sys.argv
def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)
if REV:
    if not BAK.exists(): abort("no .bak at %s" % BAK)
    TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
    print("REVERTED - autopilot.py from %s" % BAK.name); sys.exit(0)
src = TGT.read_text(encoding="utf-8")
anchor = '@router.get("/context")\n'
new = ('@router.get("/history")\n'
       'async def get_chat_history():\n'
       '    """Full conversation history (durable spine) for restore-on-refresh."""\n'
       '    return {"history": get_manager().get_history()}\n'
       '\n\n'
       '@router.get("/context")\n')
n = src.count(anchor)
if n != 1: abort("anchor x%d (want 1)" % n)
src = src.replace(anchor, new, 1)
try: ast.parse(src)
except SyntaxError as e: abort("ast.parse: %s" % e)
if DRY:
    print("would add GET /api/autopilot/history before /context"); print(CHK + " DRY RUN OK"); sys.exit(0)
BAK.parent.mkdir(parents=True, exist_ok=True)
BAK.write_text(TGT.read_text(encoding="utf-8"), encoding="utf-8")
TGT.write_text(src, encoding="utf-8")
print("APPLIED - autopilot.py: +GET /history (.bak -> %s)" % BAK.name)
