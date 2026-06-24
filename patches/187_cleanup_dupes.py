#!/usr/bin/env python3
"""dup-cleanup: evict live non-canonical duplicates (is_duplicate_of set) via the existing evict path. Reversible, pinned-safe, one gate. (042 flagged dups; nothing evicted them.)"""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # s14

MGR = ROOT / "apps" / "rldeck" / "api" / "services" / "autopilot_manager.py"
RTR = ROOT / "apps" / "rldeck" / "api" / "routers" / "autopilot.py"
BAK_DIR = ROOT / "docs" / ".bak"

CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"

# schema: a complete function-wrapper inserted before evict_context's wrapper.
SCHEMA_OPENER = (
    '    {\n        "type": "function",\n        "function": {\n'
    '            "name": "evict_context",'
)
SCHEMA_NEW = (
    '    {\n        "type": "function",\n        "function": {\n'
    '            "name": "cleanup_duplicates",\n'
    '            "description": "Evict every turn flagged as an exact duplicate of an '
    'earlier turn (is_duplicate_of in the context manifest). Reversible, never touches '
    'pinned or already-evicted turns; the earlier canonical copy of each duplicate stays '
    'in context. Reclaims tokens lost to repeated reads or tool results.",\n'
    '            "parameters": {"type": "object", "properties": {}},\n'
    '        },\n'
    '    },\n'
    + SCHEMA_OPENER
)

DISPATCH_ANCHOR = '            "evict_context":               self._tool_evict_context,'
DISPATCH_NEW = (
    '            "cleanup_duplicates":          self._tool_cleanup_duplicates,\n'
    + DISPATCH_ANCHOR
)

BODY_ANCHOR = '    async def _tool_evict_context(self, args: Dict[str, Any]) -> Dict[str, Any]:'
BODY_NEW = (
    '    async def _tool_cleanup_duplicates(self, args: Dict[str, Any]) -> Dict[str, Any]:\n'
    '        from apps.rldeck.api.services.autopilot.store.store_cleanup import context_manifest\n'
    '        rows = context_manifest(self._session_id)\n'
    '        dups = [r["event_id"] for r in rows\n'
    '                if r.get("is_duplicate_of") and r.get("state") == "live" and not r.get("pinned")]\n'
    '        if not dups:\n'
    '            return {"evicted": 0, "turn_ids": [], "note": "no live duplicates"}\n'
    '        return await self._tool_evict_context({"turn_ids": dups, "stub": "[duplicate of an earlier turn]"})\n'
    '\n'
    + BODY_ANCHOR
)

RTR_ANCHOR = '@router.post("/evict")\nasync def evict_turns(req: TurnIdsRequest):'
RTR_NEW = (
    '@router.post("/cleanup_dupes")\n'
    'async def cleanup_dupes():\n'
    '    """Evict flagged duplicate turns (reversible) through the one gate - panel dup-cleanup button."""\n'
    '    return await get_manager().execute_tool("cleanup_duplicates", {})\n'
    '\n\n'
    + RTR_ANCHOR
)

MGR_EDITS = [(SCHEMA_OPENER, SCHEMA_NEW), (DISPATCH_ANCHOR, DISPATCH_NEW), (BODY_ANCHOR, BODY_NEW)]
RTR_EDITS = [(RTR_ANCHOR, RTR_NEW)]


def main():
    dry = "--dry-run" in sys.argv
    revert = "--revert" in sys.argv
    mgr_bak = BAK_DIR / "autopilot_manager.py.pre187.bak"
    rtr_bak = BAK_DIR / "autopilot.py.pre187.bak"

    if revert:
        if not (mgr_bak.exists() and rtr_bak.exists()):
            print(f"{CROSS} ABORT (nothing written): missing .bak")
            return
        MGR.write_text(mgr_bak.read_text())
        RTR.write_text(rtr_bak.read_text())
        print(f"REVERTED manager + router from .bak {CHECK}")
        return

    msrc = MGR.read_text()
    rsrc = RTR.read_text()

    for anchor, _ in MGR_EDITS:
        if msrc.count(anchor) != 1:
            print(f"{CROSS} ABORT (nothing written): manager anchor x{msrc.count(anchor)}: {anchor[:50]!r}")
            return
    for anchor, _ in RTR_EDITS:
        if rsrc.count(anchor) != 1:
            print(f"{CROSS} ABORT (nothing written): router anchor x{rsrc.count(anchor)}: {anchor[:50]!r}")
            return

    mout = msrc
    for anchor, repl in MGR_EDITS:
        mout = mout.replace(anchor, repl, 1)
    rout = rsrc
    for anchor, repl in RTR_EDITS:
        rout = rout.replace(anchor, repl, 1)

    for label, text in (("manager", mout), ("router", rout)):
        try:
            ast.parse(text)
        except SyntaxError as e:
            print(f"{CROSS} ABORT (nothing written): {label} ast.parse - {e}")
            return

    if dry:
        print(f"{GLASS} DRY RUN OK {CHECK}  manager +3 edits, router +1; both ast.parse clean")
        return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    mgr_bak.write_text(msrc)
    rtr_bak.write_text(rsrc)
    MGR.write_text(mout)
    RTR.write_text(rout)
    print(f"APPLIED {CHECK}  cleanup_duplicates tool+schema+dispatch (manager) + /cleanup_dupes (router); .baks written")


if __name__ == "__main__":
    main()
