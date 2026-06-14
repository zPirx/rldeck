#!/usr/bin/env python3
"""patch031b: wire compaction into the live SSE loop. Adds
maybe_compact_history to AutopilotManager and a guarded pre-call invocation at
the top of routers/autopilot.py:_run_agent_loop. Soft-threshold trigger (n_ctx
not surfaced; hard-aware floor deferred -> ROADMAP s9). Anchored, idempotent.
Modes: --dry-run / --apply (default) / --revert. ASCII source; glyphs in prints."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
CHECK = "\u2705"
GLASS = "\U0001f50d"
CROSS = "\u274c"

MANAGER = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
ROUTER = ROOT / "apps/rldeck/api/routers/autopilot.py"

ANCHOR_M = "    def record_prompt_tokens(self, n: Any) -> None:"
ANCHOR_R = "        round_count += 1\n"

METHOD_BODY = r'''
    async def maybe_compact_history(self, connector, options=None):
        """patch031b: fold the active context when it exceeds the soft
        threshold; returns True if a fold happened (caller refreshes history).
        Soft threshold only - the model hard context size (n_ctx) is not
        surfaced in the autopilot layer yet, so the hard-aware suspend floor
        (compute_suspend_floor) is deferred (ROADMAP s9). Best-effort: a
        summarizer/LLM failure raises out and the caller proceeds unfolded."""
        from apps.rldeck.api.services.autopilot.store.store_compaction import (
            load_active_context, compact_messages,
        )
        from apps.rldeck.api.services.autopilot.context.compaction import estimate_tokens
        from apps.rldeck.api.services.autopilot.codec import convert_to_llm

        opts = options or {}
        threshold = int(opts.get("compact_threshold", 24000))
        keep_recent = int(opts.get("keep_recent_tokens", 20000))
        keep_head = int(opts.get("keep_head_turns", 2))

        msgs = load_active_context(self._session_id)
        current = getattr(self, "_last_prompt_tokens", 0) or sum(
            estimate_tokens(m) for m in msgs)
        if current <= threshold:
            return False

        async def _summarize(text):
            prompt = ("Summarize the following conversation history. Focus "
                      "strictly on: 1) the user's original goal 2) decisions "
                      "made 3) current progress 4) important context "
                      "discovered.\n\nCONVERSATION:\n" + text)
            sopts = {"temperature": 0.3, "enable_thinking": False, "max_tokens": 2048}
            acc = []
            async for delta in connector.stream_completion_async(
                    messages=[{"role": "user", "content": prompt}],
                    tools=None, options=sopts):
                piece = delta.get("content")
                if piece:
                    acc.append(piece)
            return "".join(acc) or "[summary unavailable]"

        new_msgs = await compact_messages(
            msgs, _summarize, self._session_id,
            keep_recent_tokens=keep_recent, keep_head_turns=keep_head)
        if len(new_msgs) >= len(msgs):
            return False
        self._session_history = convert_to_llm(load_active_context(self._session_id))
        self._last_prompt_tokens = 0
        logger.info("[autopilot] compacted session %s: %d -> %d msgs",
                    self._session_id, len(msgs), len(new_msgs))
        return True
'''

CALL_BODY = r'''
        # patch031b: pre-call context compaction (fold long sessions)
        try:
            if await manager.maybe_compact_history(connector, opts):
                history = manager.get_history()
        except Exception as _ce:
            import logging
            logging.getLogger("autopilot").warning("compaction skipped: %s", _ce)
'''

EDITS = [
    (MANAGER, ANCHOR_M, METHOD_BODY.strip("\n") + "\n\n" + ANCHOR_M,
     "maybe_compact_history", "pre031b"),
    (ROUTER, ANCHOR_R, ANCHOR_R + CALL_BODY.strip("\n") + "\n",
     "patch031b: pre-call context compaction", "pre031b"),
]


def main():
    mode = "dry" if "--dry-run" in sys.argv else ("revert" if "--revert" in sys.argv else "apply")

    if mode == "revert":
        restored = 0
        for path, *_ in EDITS:
            bak = BAK / (path.name + ".pre031b.bak")
            if bak.exists():
                path.write_text(bak.read_text())
                print(f"   {path.name} <- {bak.name}")
                restored += 1
        print(f"{CHECK} REVERTED ({restored} file(s))")
        return

    plan = []
    for path, anchor, replacement, idem, _ in EDITS:
        if not path.exists():
            print(f"{CROSS} ABORT (nothing written): missing {path}")
            sys.exit(1)
        src = path.read_text()
        if idem in src:
            print(f"   SKIP (already present): {path.name} :: {idem}")
            continue
        n = src.count(anchor)
        if n != 1:
            print(f"{CROSS} ABORT (nothing written): {path.name} anchor count={n} (want 1)")
            sys.exit(1)
        new = src.replace(anchor, replacement, 1)
        try:
            ast.parse(new)
        except SyntaxError as e:
            print(f"{CROSS} ABORT (nothing written): {path.name} ast.parse -> {e}")
            sys.exit(1)
        plan.append((path, src, new, idem))

    if mode == "dry":
        if not plan:
            print(f"{GLASS} DRY RUN OK (nothing to do - all present)")
            return
        for path, src, new, idem in plan:
            print(f"{GLASS} {path.name}: anchor matched x1, would insert `{idem}` "
                  f"(+{new.count(chr(10)) - src.count(chr(10))} lines, ast OK)")
        print(f"{GLASS} DRY RUN OK ({len(plan)} file(s) would change)")
        return

    BAK.mkdir(parents=True, exist_ok=True)
    changed = 0
    for path, src, new, idem in plan:
        (BAK / (path.name + ".pre031b.bak")).write_text(src)
        path.write_text(new)
        print(f"   {path.name}: inserted `{idem}` (+{new.count(chr(10)) - src.count(chr(10))} lines)")
        changed += 1
    print(f"{CHECK} APPLIED ({changed} file(s); .bak in docs/.bak/)" if changed
          else f"{CHECK} APPLIED (no-op - all present)")


if __name__ == "__main__":
    main()
