#!/usr/bin/env python3
"""088: set_pinned store fn + pin_context/unpin_context tools through the one gate (assembler already honors pinned)."""
import sys, ast, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"

SF = ROOT / "apps/rldeck/api/services/autopilot/store/store_files.py"
OLD_SF = "def evicted_stubs(session_id):"
NEW_SF = '''def set_pinned(turn_ids, session_id, pinned=True):
    """Flip the pinned flag on turns. Pinned turns survive eviction AND
    compaction - load_active_context emits a pinned turn live regardless of
    in_context (0 folded / 2 evicted). Append-only; content untouched. Returns rows changed."""
    if not turn_ids:
        return 0
    c = connect()
    try:
        n = 0
        for tid in turn_ids:
            cur = c.execute(
                "UPDATE chat_turns SET pinned=? WHERE event_id=?",
                (1 if pinned else 0, tid))
            n += cur.rowcount
        c.commit()
        return n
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
            "name": "pin_context",
            "description": "Pin one or more turns so they survive compaction AND eviction - a pinned turn stays live in context regardless of position (works on active, folded, or evicted turns). Pass event_ids from the context manifest. Release with unpin_context.",
            "parameters": {
                "type": "object",
                "properties": {
                    "turn_ids": {"type": "array", "items": {"type": "string"}, "description": "event_ids of turns to pin"},
                },
                "required": ["turn_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "unpin_context",
            "description": "Remove the pin from one or more turns; they return to normal fold/evict eligibility.",
            "parameters": {
                "type": "object",
                "properties": {
                    "turn_ids": {"type": "array", "items": {"type": "string"}, "description": "event_ids of turns to unpin"},
                },
                "required": ["turn_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "evict_context",'''

OLD_D = '            "restore_context":             self._tool_restore_context,'
NEW_D = '''            "restore_context":             self._tool_restore_context,
            "pin_context":                 self._tool_pin_context,
            "unpin_context":               self._tool_unpin_context,'''

OLD_B = '''    async def _tool_restore_context(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_files import restore_evicted
        turn_ids = args.get("turn_ids") or []
        n = restore_evicted(turn_ids, self._session_id)
        self._refresh_active_context()
        return {"restored": n, "turn_ids": turn_ids}'''
NEW_B = OLD_B + '''

    async def _tool_pin_context(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_files import set_pinned
        turn_ids = args.get("turn_ids") or []
        n = set_pinned(turn_ids, self._session_id, pinned=True)
        self._refresh_active_context()
        return {"pinned": n, "turn_ids": turn_ids}

    async def _tool_unpin_context(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_files import set_pinned
        turn_ids = args.get("turn_ids") or []
        n = set_pinned(turn_ids, self._session_id, pinned=False)
        self._refresh_active_context()
        return {"unpinned": n, "turn_ids": turn_ids}'''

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
        shutil.copy2(f, BAK / (f.name + ".pre088.bak"))
        f.write_text(src)
        print(f"\u2705 APPLIED: {f.name} (.bak saved)")

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        n = 0
        for f in {e[0] for e in EDITS}:
            b = BAK / (f.name + ".pre088.bak")
            if b.exists():
                shutil.copy2(b, f); n += 1
        print(f"\u2705 REVERTED: restored {n} file(s)")
        return
    run(write=(mode != "--dry-run"))
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 2 files, 4 anchors matched (1 each), ast.parse clean")

main()
