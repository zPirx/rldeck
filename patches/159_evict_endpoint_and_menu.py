#!/usr/bin/env python3
"""159: /evict endpoint (mirrors /restore via evict_context) + kebab 'Evict' item for live turns. recall deferred (it's a read-peek, not a mutation verb)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

ROUTER = ROOT / "apps/rldeck/api/routers/autopilot.py"
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK_R = ROOT / "docs/.bak/autopilot.py.pre159.bak"
BAK_P = ROOT / "docs/.bak/AutopilotPanel.tsx.pre159.bak"

# --- backend: add /evict right after /restore ---
R_OLD = '''@router.post("/restore")
async def restore_turns(req: TurnIdsRequest):
    """Un-evict turns (no pin) through the one gate - panel restore button."""
    return await get_manager().execute_tool("restore_context", {"turn_ids": req.turn_ids})'''
R_NEW = R_OLD + '''


@router.post("/evict")
async def evict_turns(req: TurnIdsRequest):
    """Evict turns from active context (reversible, pinned-safe) through the one gate - kebab evict."""
    return await get_manager().execute_tool("evict_context", {"turn_ids": req.turn_ids})'''

# --- frontend: widen the action union (3 spots) + add Evict menu item ---
# 1) MessageBubble onAction prop type
P1_OLD = '  onAction?: (eventId: number, action: "pin" | "unpin" | "restore") => void;'
P1_NEW = '  onAction?: (eventId: number, action: "pin" | "unpin" | "restore" | "evict") => void;'

# 2) menu item list: add Evict for live (non-evicted, non-folded) turns
MENU_OLD = '''          {(msg.pinned ? [["unpin", "Unpin"]] : [["pin", "Pin"]])
            .concat(msg.state === "evicted" ? [["restore", "Restore"]] : [])
            .map(([act, label]) => ('''
MENU_NEW = '''          {(msg.pinned ? [["unpin", "Unpin"]] : [["pin", "Pin"]])
            .concat(msg.state === "evicted" ? [["restore", "Restore"]] : [])
            .concat(msg.state === "live" && !msg.pinned ? [["evict", "Evict"]] : [])
            .map(([act, label]) => ('''

# 3) handler endpoint map
H_OLD = '    const ep = action === "pin" ? "/pin" : action === "unpin" ? "/unpin" : "/restore";'
H_NEW = '    const ep = action === "pin" ? "/pin" : action === "unpin" ? "/unpin" : action === "evict" ? "/evict" : "/restore";'

# 4) handler signature type
HS_OLD = '  const handleBubbleAction = useCallback((eventId: number, action: "pin" | "unpin" | "restore") => {'
HS_NEW = '  const handleBubbleAction = useCallback((eventId: number, action: "pin" | "unpin" | "restore" | "evict") => {'

def main():
    if REV:
        ok = True
        for bak, tgt in ((BAK_R, ROUTER), (BAK_P, PANEL)):
            if bak.exists(): tgt.write_text(bak.read_text())
            else: ok = False
        print("REVERTED (check)" if ok else "ABORT (nothing written): a .bak missing"); return

    rsrc = ROUTER.read_text()
    psrc = PANEL.read_text()
    checks = [("router /restore", rsrc, R_OLD), ("onAction type", psrc, P1_OLD),
              ("menu list", psrc, MENU_OLD), ("handler ep", psrc, H_OLD), ("handler sig", psrc, HS_OLD)]
    for label, src, a in checks:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return

    rout = rsrc.replace(R_OLD, R_NEW)
    pout = psrc.replace(P1_OLD, P1_NEW).replace(MENU_OLD, MENU_NEW).replace(H_OLD, H_NEW).replace(HS_OLD, HS_NEW)

    if DRY:
        print("DRY RUN OK (check): /evict endpoint mirrors /restore; kebab gains Evict for live unpinned turns; action union widened (5 anchors 1x)")
        return
    BAK_R.parent.mkdir(parents=True, exist_ok=True)
    BAK_R.write_text(rsrc); ROUTER.write_text(rout)
    BAK_P.write_text(psrc); PANEL.write_text(pout)
    print("APPLIED (check): /evict route + kebab Evict item (2 files, .baks written)")

main()
