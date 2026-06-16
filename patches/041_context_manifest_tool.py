#!/usr/bin/env python3
"""patch041: register context_manifest agent tool through the one execute_tool gate."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TARGET = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
BAK = ROOT / "docs/.bak/autopilot_manager.py.pre041.bak"

A_SCHEMA = "TOOL_SCHEMAS: List[Dict[str, Any]] = ["
NEW_SCHEMA = r'''
    {
        "type": "function",
        "function": {
            "name": "context_manifest",
            "description": "List the turns in the current session with their context state (active/evicted/folded), pinned flag, and a short preview. Use this to choose event_ids to pass to evict_context or restore_context.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },'''

A_DISPATCH = "        dispatch = {"
NEW_DISPATCH = '\n            "context_manifest":            self._tool_context_manifest,'

A_METHODS = "    async def _tool_get_status(self, args: Dict[str, Any]) -> Dict[str, Any]:"
NEW_METHODS = r'''    async def _tool_context_manifest(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_cleanup import context_manifest
        return {"items": context_manifest(self._session_id)}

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
    edits = [(A_SCHEMA, A_SCHEMA + NEW_SCHEMA, "TOOL_SCHEMAS list head"),
             (A_DISPATCH, A_DISPATCH + NEW_DISPATCH, "execute_tool dispatch dict"),
             (A_METHODS, NEW_METHODS + A_METHODS, "_tool_get_status (insert before)")]
    for anchor, _, label in edits:
        n = src.count(anchor)
        if n != 1:
            print("\u274c ABORT (nothing written): anchor [%s] found %d times (want 1)" % (label, n)); return
    out = src
    for anchor, repl, _ in edits:
        out = out.replace(anchor, repl, 1)
    try:
        ast.parse(out)
    except SyntaxError as e:
        print("\u274c ABORT (nothing written): modified file fails ast.parse: %s" % e); return
    if mode == "--dry-run":
        print("\U0001f50d 3 anchors matched x1; ast.parse OK; +%d lines" % (out.count("\n") - src.count("\n")))
        print("\u2705 DRY RUN OK"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); TARGET.write_text(out)
    print("\u2705 APPLIED: context_manifest schema + dispatch + method; .bak -> %s" % BAK.name)

main(sys.argv)
