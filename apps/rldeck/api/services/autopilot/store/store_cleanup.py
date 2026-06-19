"""Context manifest read (manifest v0 + dedup). The destructive cleanup family
(drop/delete) is deferred - it needs set_turn_status_range, still unported (s9).
This file holds only the pure-read manifest for now. One-way dep on the spine."""
import hashlib
from apps.rldeck.api.services.autopilot.store.store_db import connect


def list_summaries(session_id):
    # Compactions panel read: segmented-compaction summaries for a session.
    from apps.rldeck.api.services.autopilot.context.tokenizer import count_text
    # Pure read, never raises. Excludes in_context (absent from CREATE TABLE - s9).
    c = connect()
    try:
        rows = c.execute(
            "SELECT s.event_id, s.level, s.covers_from_seq, s.covers_to_seq, s.body, "
            "(SELECT COALESCE(SUM(t.token_count),0) FROM chat_turns t JOIN events e2 ON e2.id=t.event_id "
            " WHERE e2.session_id=e.session_id AND e2.seq BETWEEN s.covers_from_seq AND s.covers_to_seq) AS folded_tok "
            "FROM summaries s JOIN events e ON e.id = s.event_id "
            "WHERE e.session_id = ? AND e.stream = 'chat' "
            "ORDER BY s.covers_from_seq ASC", (session_id,)).fetchall()
    except Exception:
        return []
    finally:
        c.close()
    items = []
    for eid, level, cf, ct, body, folded_tok in rows:
        b = body or ""
        prev = b.strip().replace(chr(10), " ")[:160]
        items.append({
            "event_id": eid, "level": level,
            "covers_from_seq": cf, "covers_to_seq": ct,
            "preview": prev, "length": len(b),
            "summary_tokens": count_text(b), "folded_tokens": int(folded_tok or 0),
        })
    return items


def context_manifest(session_id):
    """One cheap read: each chat turn's assembly flags so the agent (and later the
    inspector panel) can choose eviction targets - feeds evict_context. Pure read,
    never raises. is_duplicate_of = exact (length, sha1) match to the LOWEST-seq
    identical body (deterministic algorithm, not a heuristic), so the agent can
    evict redundant copies. Token/in_assembler/staleness fields are added when the
    inspector backend lands (needs the assembler's _message_from_row)."""
    c = connect()
    try:
        rows = c.execute(
            "SELECT t.event_id, e.seq, t.role, COALESCE(t.in_context,1), "
            "       COALESCE(t.pinned,0), t.status, t.evict_stub, t.content, t.token_count "
            "FROM chat_turns t JOIN events e ON e.id=t.event_id "
            "WHERE e.session_id=? AND t.role != 'compaction' "
            "ORDER BY e.seq ASC", (session_id,)).fetchall()
    except Exception:
        return []
    finally:
        c.close()
    items = []
    seen = {}  # (len, sha1) -> lowest-seq event_id with that exact body
    from apps.rldeck.api.services.autopilot.context.tokenizer import count_text
    for eid, seq, role, in_ctx, pinned, status, stub, content, tok_stored in rows:
        state = "active" if in_ctx == 1 else ("evicted" if in_ctx == 2 else "folded")
        body = content or ""
        try:
            prev = body.strip().replace("\n", " ")[:80]
        except Exception:
            prev = ""
        tok = int(tok_stored) if tok_stored is not None else (count_text(body) if body else 0)
        dup_of = None
        if body:
            key = (len(body), hashlib.sha1(body.encode("utf-8", "replace")).hexdigest())
            if key in seen:
                dup_of = seen[key]
            else:
                seen[key] = eid
        items.append({
            "event_id": eid, "seq": seq, "role": role, "status": status,
            "in_context": in_ctx, "state": state, "pinned": bool(pinned),
            "evict_stub": stub, "preview": prev, "is_duplicate_of": dup_of, "token_count": tok,
        })
    return items
