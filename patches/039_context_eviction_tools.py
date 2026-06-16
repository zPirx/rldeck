#!/usr/bin/env python3
"""patch039: register evict_context/restore_context agent tools through the one execute_tool gate (0.3/0.7)."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TARGET = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
BAK = ROOT / "docs/.bak/autopilot_manager.py.pre039.bak"

A_SCHEMA = "TOOL_SCHEMAS: List[Dict[str, Any]] = ["
NEW_SCHEMAS = r'''
    {
        "type": "function",
        "function": {
            "name": "evict_context",
            "description": "Evict one or more turns from the active context to reclaim tokens (reversible). The turn's raw content is preserved; a short stub is shown in its place until restored. Pass event_ids from the context manifest.",
            "parameters": {
                "type": "object",
                "properties": {
                    "turn_ids": {"type": "array", "items": {"type": "string"}, "description": "event_ids of turns to evict"},
                    "stub": {"type": "string", "description": "Optional short marker shown in place of the evicted turn"},
                },
                "required": ["turn_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "restore_context",
            "description": "Restore previously evicted turns back into the active context; the original bytes return verbatim.",
            "parameters": {
                "type": "object",
                "properties": {
                    "turn_ids": {"type": "array", "items": {"type": "string"}, "description": "event_ids of evicted turns to restore"},
                },
                "required": ["turn_ids"],
            },
        },
    },'''

A_DISPATCH = "        dispatch = {"
NEW_DISPATCH = ('\n            "evict_context":               self._tool_evict_context,'
                '\n            "restore_context":             self._tool_restore_context,')

A_METHODS = "    async def _tool_get_status(self, args: Dict[str, Any]) -> Dict[str, Any]:"
NEW_METHODS = r'''    async def _tool_evict_context(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_files import evict_turns
        turn_ids = args.get("turn_ids") or []
        n = evict_turns(turn_ids, self._session_id, stub=args.get("stub"))
        return {"evicted": n, "turn_ids": turn_ids}

    async def _tool_restore_context(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_files import restore_evicted
        turn_ids = args.get("turn_ids") or []
        n = restore_evicted(turn_ids, self._session_id)
        return {"restored": n, "turn_ids": turn_ids}

'''

def main(argv):
    mode = argv[1] if len(argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text()); print("\u2705 REVERTED from %s" % BAK.name)
        else:
            print("\u274c ABORT (nothing written): no .bak")
        return

    src = TARGET.read_text()
    edits = [(A_SCHEMA, A_SCHEMA + NEW_SCHEMAS, "TOOL_SCHEMAS list head"),
             (A_DISPATCH, A_DISPATCH + NEW_DISPATCH, "execute_tool dispatch dict"),
             (A_METHODS, NEW_METHODS + A_METHODS, "_tool_get_status (insert before)")]
    for anchor, _, label in edits:
        n = src.count(anchor)
        if n != 1:
            print("\u274c ABORT (nothing written): anchor [%s] found %d times (want 1)" % (label, n))
            return

    out = src
    for anchor, repl, _ in edits:
        out = out.replace(anchor, repl, 1)
    try:
        ast.parse(out)
    except SyntaxError as e:
        print("\u274c ABORT (nothing written): modified file fails ast.parse: %s" % e)
        return

    if mode == "--dry-run":
        print("\U0001f50d 3 anchors matched x1; ast.parse OK; +%d lines" % (out.count("\n") - src.count("\n")))
        print("\u2705 DRY RUN OK")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TARGET.write_text(out)
    print("\u2705 APPLIED: 2 schemas + 2 dispatch entries + 2 tool methods; .bak -> %s" % BAK.name)

main(sys.argv)
