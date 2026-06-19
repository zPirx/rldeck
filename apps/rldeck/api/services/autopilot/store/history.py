"""Append-only chat-turn persistence for the autopilot spine.
Lineage: dev-center session_store.save_turns/load_turns + store_db._message_from_row.
2b scope: raw idempotent persist + raw seq-order reload. NO compaction assembler
(load_active_context = Patch 3); NO path-derivation / store_files evict (Patch 4)."""
import logging
import json as _json
from .store_db import connect, next_seq, _now, _message_from_row, _serialize_tool_calls


def _row_from_message(msg):
    """agent_types dataclass -> chat_turns row tuple (role, content, thinking, tcj, details)."""
    role = getattr(msg, "role", "")
    if role == "user":
        return (role, getattr(msg, "content", "") or "", None, None, None)
    if role == "assistant":
        return (role, getattr(msg, "content", "") or "",
                getattr(msg, "thinking", None),
                _serialize_tool_calls(getattr(msg, "tool_calls", [])), None)
    if role == "tool_result":
        payload = _json.dumps({
            "tool_call_id": getattr(msg, "tool_call_id", ""),
            "is_error": bool(getattr(msg, "is_error", False)),
        })
        return (role, getattr(msg, "content", "") or "", None, payload,
                getattr(msg, "details", None))
    if role == "compaction":
        payload = _json.dumps({
            "first_kept_entry_id": getattr(msg, "first_kept_entry_id", ""),
            "read_files": getattr(msg, "read_files", []),
            "modified_files": getattr(msg, "modified_files", []),
        })
        return (role, getattr(msg, "summary", "") or "", None, payload, None)
    return (role, getattr(msg, "content", "") or "", None, None, None)


def save_turns(messages, session_id):
    """Append turns whose msg.id is not stored yet. Idempotent, append-only.
    Each turn inserts in its OWN try/except so one collision is logged + skipped,
    never aborting the batch. Returns count inserted."""
    c = connect()
    try:
        existing = {r[0] for r in c.execute("SELECT event_id FROM chat_turns").fetchall()}
        inserted = 0
        for msg in messages:
            mid = getattr(msg, "id", None)
            role = getattr(msg, "role", "")
            if role == "compaction":      # owned by summaries table (Patch 3)
                continue
            if not mid or mid in existing:
                continue
            try:
                row_role, content, thinking, tcj, details = _row_from_message(msg)
                from apps.rldeck.api.services.autopilot.context.tokenizer import count_text
                _tok = count_text(content or "")
                seq = next_seq(c)
                c.execute(
                    "INSERT INTO events(id, ts, seq, stream, type, session_id) "
                    "VALUES (?,?,?,?,?,?)",
                    (mid, _now(), seq, "chat", "chat_turn", session_id))
                c.execute(
                    "INSERT INTO chat_turns(event_id, role, content, thinking, "
                    "tool_calls_json, details, status, pinned, path, token_count) "
                    "VALUES (?,?,?,?,?,?, 'active', 0, NULL, ?)",
                    (mid, row_role, content, thinking, tcj, details, _tok))
                existing.add(mid)
                inserted += 1
            except Exception as _e:
                logging.warning("[save_turns] skipped id=%s: %s", str(mid)[:8], _e)
        c.commit()
        return inserted
    finally:
        c.close()


def load_turns(session_id):
    """Rebuild a session in seq order (raw). Folded/compacted reload = Patch 3."""
    c = connect()
    try:
        rows = c.execute(
            "SELECT t.event_id, t.role, t.content, t.thinking, "
            "       t.tool_calls_json, t.details "
            "FROM chat_turns t JOIN events e ON e.id = t.event_id "
            "WHERE e.session_id = ? ORDER BY e.seq ASC", (session_id,)).fetchall()
        return [_message_from_row(r[0], r[1], r[2], r[3], r[4], r[5]) for r in rows]
    finally:
        c.close()


def rename_session(old_id, new_id):
    """Re-key all events old_id -> new_id (append-only: turns preserved,
    only their session_id changes). Returns rows moved."""
    c = connect()
    try:
        cur = c.execute("UPDATE events SET session_id=? WHERE session_id=?", (new_id, old_id))
        c.commit()
        return cur.rowcount
    finally:
        c.close()


def list_sessions():
    """Distinct session_ids, most-recently-active first."""
    c = connect()
    try:
        return [r[0] for r in c.execute(
            "SELECT e.session_id FROM events e WHERE e.session_id IS NOT NULL "
            "GROUP BY e.session_id ORDER BY MAX(e.seq) DESC").fetchall()]
    finally:
        c.close()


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
