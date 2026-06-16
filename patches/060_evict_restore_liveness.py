#!/usr/bin/env python3
"""patch060: evict/restore tools were store-only - rebuild live _session_history + reset server-exact so eviction takes effect on the NEXT round and the token count drops immediately (mirrors maybe_compact_history)."""
import sys
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
BAK = ROOT / "docs/.bak" / "autopilot_manager.py.pre060.bak"

# 1. the helper, inserted right before _tool_evict_context
HELPER_ANCHOR = "    async def _tool_evict_context(self, args: Dict[str, Any]) -> Dict[str, Any]:"
HELPER = '''    def _refresh_active_context(self) -> None:
        """patch060: rebuild the live in-memory context from the store after a
        context-mutating tool (evict/restore) so the change applies on the NEXT
        LLM round, not next turn, and estimate_tokens/get_context reflect it at
        once. Mirrors maybe_compact_history's post-fold refresh."""
        from apps.rldeck.api.services.autopilot.store.store_compaction import load_active_context
        from apps.rldeck.api.services.autopilot.codec import convert_to_llm
        self._session_history = convert_to_llm(load_active_context(self._session_id))
        self._last_prompt_tokens = 0

'''

# 2. evict: insert refresh before its return
EVICT_ANCHOR = '        n = evict_turns(turn_ids, self._session_id, stub=args.get("stub"))\n        return {"evicted": n, "turn_ids": turn_ids}'
EVICT_NEW = '        n = evict_turns(turn_ids, self._session_id, stub=args.get("stub"))\n        self._refresh_active_context()\n        return {"evicted": n, "turn_ids": turn_ids}'

# 3. restore: insert refresh before its return
RESTORE_ANCHOR = '        n = restore_evicted(turn_ids, self._session_id)\n        return {"restored": n, "turn_ids": turn_ids}'
RESTORE_NEW = '        n = restore_evicted(turn_ids, self._session_id)\n        self._refresh_active_context()\n        return {"restored": n, "turn_ids": turn_ids}'

EDITS = [
    ("helper", HELPER_ANCHOR, HELPER + HELPER_ANCHOR),
    ("evict", EVICT_ANCHOR, EVICT_NEW),
    ("restore", RESTORE_ANCHOR, RESTORE_NEW),
]

CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"

    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no backup at {BAK}")
            return
        TARGET.write_text(BAK.read_text())
        print(f"{CHECK} REVERTED autopilot_manager.py from {BAK.name}")
        return

    src = TARGET.read_text()
    if "_refresh_active_context" in src:
        print(f"{CROSS} ABORT (nothing written): _refresh_active_context already present (idempotent guard)")
        return

    new = src
    for name, anchor, repl in EDITS:
        c = new.count(anchor)
        if c != 1:
            print(f"{CROSS} ABORT (nothing written): {name} anchor count {c} != 1")
            return
        new = new.replace(anchor, repl, 1)

    try:
        ast.parse(new)
    except SyntaxError as e:
        print(f"{CROSS} ABORT (nothing written): ast.parse failed: {e}")
        return

    added = new.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print(f"{GLASS} dry-run: helper + evict + restore refresh, all 3 anchors matched once (+{added} lines)")
        print(f"{CHECK} DRY RUN OK")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TARGET.write_text(new)
    print(f"{CHECK} APPLIED: evict/restore now refresh live context + reset server-exact (+{added} lines); backup {BAK.name}")


if __name__ == "__main__":
    main()
