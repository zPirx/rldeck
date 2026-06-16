"""Context manifest read (manifest v0). The destructive cleanup family
(drop/delete) is deferred - it needs set_turn_status_range, still unported (s9).
This file holds only the pure-read manifest for now. One-way dep on the spine."""
from apps.rldeck.api.services.autopilot.store.store_db import connect


def context_manifest(session_id):
    """One cheap read: each chat turn's assembly flags so the agent (and later the
    inspector panel) can choose eviction targets - feeds evict_context. Pure read,
    never raises. Subset of dev-center's manifest; token/dedup/staleness fields are
    added when the inspector backend lands."""
    c = connect()
    try:
        rows = c.execute(
            "SELECT t.event_id, e.seq, t.role, COALESCE(t.in_context,1), "
            "       COALESCE(t.pinned,0), t.status, t.evict_stub, t.content "
            "FROM chat_turns t JOIN events e ON e.id=t.event_id "
            "WHERE e.session_id=? AND t.role != 'compaction' "
            "ORDER BY e.seq ASC", (session_id,)).fetchall()
    except Exception:
        return []
    finally:
        c.close()
    items = []
    for eid, seq, role, in_ctx, pinned, status, stub, content in rows:
        state = "active" if in_ctx == 1 else ("evicted" if in_ctx == 2 else "folded")
        try:
            prev = (content or "").strip().replace("\n", " ")[:80]
        except Exception:
            prev = ""
        items.append({
            "event_id": eid, "seq": seq, "role": role, "status": status,
            "in_context": in_ctx, "state": state, "pinned": bool(pinned),
            "evict_stub": stub, "preview": prev,
        })
    return items
