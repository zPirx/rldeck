#!/usr/bin/env python3
"""089: read_turns store fn + recall_turn tool - transient peek by id, no state change."""
import sys, ast, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"

SF = ROOT / "apps/rldeck/api/services/autopilot/store/store_files.py"
OLD_SF = "def evicted_stubs(session_id):"
NEW_SF = '''def read_turns(turn_ids, session_id):
    """Pure read: [{turn_id, role, content}] for the given ids regardless of
    in_context (active/folded/evicted). Used by recall_turn for a transient peek
    that changes NO state. Missing ids are skipped; [] on empty."""
    if not turn_ids:
        return []
    c = connect()
    try:
        out = []
        for tid in turn_ids:
            r = c.execute(
                "SELECT role, content FROM chat_turns WHERE event_id=?",
                (tid,)).fetchone()
            if r is not None:
                out.append({"turn_id": tid, "role": r[0], "content": r[1] or ""})
        return out
    finally:
        c.close()
def evicted_stubs(session_id):'''

MGR = ROOT / "apps/rldeck/api/services/autopilot_manager.py"

OLD_SCHEMA = '''    {
        "type": "function",
        "function": {
            "name": "evict_context",'''
NEW_SCHEMA = '''    {
        "type": "function",
        "function": {
            "name": "recall_turn",
            "description": "Read the full content of one or more turns by event_id for a one-time look, WITHOUT restoring or pinning them - works on active, folded, or evicted turns. The content returns to you transiently and folds away normally; use this to check what a turn said without permanently re-adding it. To KEEP a turn, use pin_context instead.",
            "parameters": {
                "type": "object",
                "properties": {
                    "turn_ids": {"type": "array", "items": {"type": "string"}, "description": "event_ids of turns to read"},
                },
                "required": ["turn_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "evict_context",'''

OLD_D = '            "unpin_context":               self._tool_unpin_context,'
NEW_D = '''            "unpin_context":               self._tool_unpin_context,
            "recall_turn":                 self._tool_recall_turn,'''

OLD_B = '''    async def _tool_unpin_context(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_files import set_pinned
        turn_ids = args.get("turn_ids") or []
        n = set_pinned(turn_ids, self._session_id, pinned=False)
        self._refresh_active_context()
        return {"unpinned": n, "turn_ids": turn_ids}'''
NEW_B = OLD_B + '''

    async def _tool_recall_turn(self, args: Dict[str, Any]) -> Dict[str, Any]:
        # 089: transient peek - read content by id, NO state change (not restored,
        # not pinned). Enters context only as this tool_result; folds away normally.
        from apps.rldeck.api.services.autopilot.store.store_files import read_turns
        turn_ids = args.get("turn_ids") or []
        rows = read_turns(turn_ids, self._session_id)
        return {"recalled": len(rows), "turns": rows}'''

EDITS = [(SF, OLD_SF, NEW_SF), (MGR, OLD_SCHEMA, NEW_SCHEMA), (MGR, OLD_D, NEW_D), (MGR, OLD_B, NEW_B)]

def run(write):
    by_file = {}
    for f, _, _ in EDITS:
        by_file.setdefault(f, f.read_text())
    for f, old, new in EDITS:
        if by_file[f].count(old) != 1:
            print(f"\u274c ABORT (nothing written): {f.name} anchor matched {by_file[f].count(old)}x (expected 1)")
            sys.exit(1)
        by_file[f] = by_file[f].replace(old, new, 1)
    for f, src in by_file.items():
        ast.parse(src)
    if not write:
        return
    BAK.mkdir(parents=True, exist_ok=True)
    for f, src in by_file.items():
        shutil.copy2(f, BAK / (f.name + ".pre089.bak"))
        f.write_text(src)
        print(f"\u2705 APPLIED: {f.name} (.bak saved)")

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        n = 0
        for f in {e[0] for e in EDITS}:
            b = BAK / (f.name + ".pre089.bak")
            if b.exists():
                shutil.copy2(b, f); n += 1
        print(f"\u2705 REVERTED: restored {n} file(s)")
        return
    run(write=(mode != "--dry-run"))
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 2 files, 4 anchors matched (1 each), ast.parse clean")

main()
