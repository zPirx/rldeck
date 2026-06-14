#!/usr/bin/env python3
"""patch031a: the compaction fold ENGINE (no loop wiring; that is 031b).
Appends mark_out_of_context -> history.py and async compact_messages ->
store_compaction.py. Summarizer is injected (adapter-agnostic + testable).
Idempotent (skips if the def is already present). Modes: --dry-run / --apply
(default) / --revert. ASCII source; glyphs only in runtime prints."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"

CHECK = "\u2705"      # green check
GLASS = "\U0001f50d"  # magnifying glass
CROSS = "\u274c"      # red cross

HISTORY = ROOT / "apps/rldeck/api/services/autopilot/store/history.py"
STORE_COMPACTION = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"

MARK_FN = '''

def mark_out_of_context(turn_ids, session_id):
    """patch031a: fold raw turns into a summary by setting in_context=0.
    Append-only - rows stay, only the flag flips (reversible). Returns the
    count of turns updated."""
    if not turn_ids:
        return 0
    from apps.rldeck.api.services.autopilot.store.store_db import connect
    c = connect()
    try:
        n = 0
        for tid in turn_ids:
            cur = c.execute(
                "UPDATE chat_turns SET in_context=0 WHERE event_id=?", (tid,))
            n += cur.rowcount
        c.commit()
        return n
    finally:
        c.close()
'''

COMPACT_FN = '''

async def compact_messages(messages, summarize, session_id,
                           keep_recent_tokens=20000, keep_head_turns=2):
    """patch031a: fold messages[:cut] into ONE level-1 summary segment,
    persist it, mark the folded raw out of context, return [summary]+tail.
    `summarize` is an async callable (text)->str (injected: adapter-agnostic +
    testable). Segmented (no telephone game): prior CompactionMessages stand and
    are never re-summarized. NON-destructive: rows stay; only in_context flips.
    Returns the new message list (unchanged on a no-op)."""
    from apps.rldeck.api.services.autopilot.context.compaction import (
        find_cut_point, serialize_conversation, extract_file_ops,
    )
    from apps.rldeck.api.services.autopilot.agent_types import CompactionMessage
    from apps.rldeck.api.services.autopilot.store.history import mark_out_of_context

    cut_idx = find_cut_point(messages, keep_recent_tokens, keep_head_turns)
    if cut_idx <= 0:
        return messages
    cut_region = messages[:cut_idx]
    to_keep = messages[cut_idx:]
    to_summarize = [m for m in cut_region if not isinstance(m, CompactionMessage)]
    if not to_summarize:
        return messages
    if not [m for m in to_keep if not isinstance(m, CompactionMessage)]:
        return messages  # refuse: would leave a summaries-only context

    first_kept_id = to_keep[0].id if to_keep else ""
    text = serialize_conversation(to_summarize)
    summary = await summarize(text)

    new_read, new_modified = extract_file_ops(to_summarize)
    c_msg = CompactionMessage(
        summary=summary or "", first_kept_entry_id=first_kept_id,
        read_files=new_read, modified_files=new_modified)

    cf = ct = None
    try:
        folded_ids = [m.id for m in to_summarize if getattr(m, "id", None)]
        folded_seqs = []
        conn = connect()
        try:
            for _fid in folded_ids:
                _r = conn.execute(
                    "SELECT seq FROM events WHERE id=?", (_fid,)).fetchone()
                if _r and _r[0] is not None:
                    folded_seqs.append(_r[0])
        finally:
            conn.close()
        if folded_seqs:
            folded_seqs.sort()
            cf, ct = folded_seqs[0], folded_seqs[-1]
        c_msg.covers_from_seq = cf
        c_msg.covers_to_seq = ct
        save_compaction_summary(c_msg, cf, ct, session_id, level=1, supersedes=None)
        mark_out_of_context(folded_ids, session_id)
    except Exception as _e:
        import logging
        logging.warning("[COMPACT] persist failed: %s", _e)

    return [c_msg] + to_keep
'''

TARGETS = [
    (HISTORY, "def mark_out_of_context", MARK_FN),
    (STORE_COMPACTION, "async def compact_messages", COMPACT_FN),
]


def main():
    mode = "dry" if "--dry-run" in sys.argv else ("revert" if "--revert" in sys.argv else "apply")

    if mode == "revert":
        restored = 0
        for path, _, _ in TARGETS:
            bak = BAK / (path.name + ".pre031a.bak")
            if bak.exists():
                path.write_text(bak.read_text())
                print(f"   {path.name} <- {bak.name}")
                restored += 1
        print(f"{CHECK} REVERTED ({restored} file(s))")
        return

    plan = []
    for path, marker, fn_text in TARGETS:
        if not path.exists():
            print(f"{CROSS} ABORT (nothing written): missing {path}")
            sys.exit(1)
        src = path.read_text()
        if marker in src:
            print(f"   SKIP (already present): {path.name} :: {marker}")
            continue
        new_text = src.rstrip("\n") + "\n" + fn_text
        try:
            ast.parse(new_text)
        except SyntaxError as e:
            print(f"{CROSS} ABORT (nothing written): {path.name} ast.parse -> {e}")
            sys.exit(1)
        plan.append((path, src, new_text, marker))

    if mode == "dry":
        if not plan:
            print(f"{GLASS} DRY RUN OK (nothing to do - all defs present)")
            return
        for path, src, new_text, marker in plan:
            added = new_text.count("\n") - src.count("\n")
            print(f"{GLASS} would append `{marker}` to {path.name} (+{added} lines, ast OK)")
        print(f"{GLASS} DRY RUN OK ({len(plan)} file(s) would change)")
        return

    BAK.mkdir(parents=True, exist_ok=True)
    changed = 0
    for path, src, new_text, marker in plan:
        (BAK / (path.name + ".pre031a.bak")).write_text(src)
        path.write_text(new_text)
        added = new_text.count("\n") - src.count("\n")
        print(f"   {path.name}: appended `{marker}` (+{added} lines)")
        changed += 1
    print(f"{CHECK} APPLIED ({changed} file(s); .bak in docs/.bak/)" if changed
          else f"{CHECK} APPLIED (no-op - all present)")


if __name__ == "__main__":
    main()
