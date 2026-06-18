#!/usr/bin/env python3
"""091: POST /pin /unpin /restore endpoints (through execute_tool) for the Context panel buttons."""
import sys, ast, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
F = ROOT / "apps/rldeck/api/routers/autopilot.py"

OLD = '@router.get("/manifest")'
NEW = '''class TurnIdsRequest(BaseModel):
    turn_ids: List[str]


@router.post("/pin")
async def pin_turns(req: TurnIdsRequest):
    """Pin turns (survive fold+evict) through the one gate - panel pin button."""
    return await get_manager().execute_tool("pin_context", {"turn_ids": req.turn_ids})


@router.post("/unpin")
async def unpin_turns(req: TurnIdsRequest):
    """Remove pins through the one gate."""
    return await get_manager().execute_tool("unpin_context", {"turn_ids": req.turn_ids})


@router.post("/restore")
async def restore_turns(req: TurnIdsRequest):
    """Un-evict turns (no pin) through the one gate - panel restore button."""
    return await get_manager().execute_tool("restore_context", {"turn_ids": req.turn_ids})


@router.get("/manifest")'''

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    b = BAK / (F.name + ".pre091.bak")
    if mode == "--revert":
        if b.exists():
            shutil.copy2(b, F); print("\u2705 REVERTED: autopilot.py from docs/.bak/")
        return
    src = F.read_text()
    if src.count(OLD) != 1:
        print(f"\u274c ABORT (nothing written): /manifest anchor matched {src.count(OLD)}x (expected 1)")
        sys.exit(1)
    out = src.replace(OLD, NEW, 1)
    ast.parse(out)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 1 anchor, ast.parse clean, +3 routes +1 request model")
        return
    BAK.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, b)
    F.write_text(out)
    print("\u2705 APPLIED: autopilot.py <- /pin /unpin /restore added (1 anchor, .bak saved)")

main()
