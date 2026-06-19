"""Eviction overlay for the autopilot context spine (ported from dev-center
store_files.py @patch100/542). in_context=2 + evict_stub; load_active_context
already emits the stub in place. Append-only: `content` is NEVER overwritten,
so restore returns bytes verbatim. Divergence from dev-center: the
invalidate_loaded_files_memo() calls are dropped - rldeck has no loaded-files
index yet (Phase 5). One-way dep on the spine."""
from apps.rldeck.api.services.autopilot.store.store_db import connect


def evict_turns(turn_ids, session_id, stub=None, kb_event_id=None,
                skill=None, tags=None):
    """Evict raw turn bodies from context (in_context=2) and stash a short stub.
    kb_event_id/skill/tags accepted for Phase 5 finding-capture; today only the
    stub is stored. No-op for ids not present or already evicted. Returns rows changed."""
    if not turn_ids:
        return 0
    _stub = stub if stub is not None else "[evicted from context]"
    c = connect()
    try:
        n = 0
        for tid in turn_ids:
            cur = c.execute(
                "UPDATE chat_turns SET in_context=2, evict_stub=? "
                "WHERE event_id=? AND COALESCE(in_context,1)=1",
                (_stub, tid))
            n += cur.rowcount
        c.commit()
        return n
    finally:
        c.close()


def restore_evicted(turn_ids, session_id):
    """Bring evicted turns back (2 -> 1) and clear the stub. Original content
    untouched, so bytes return verbatim. Returns rows changed."""
    if not turn_ids:
        return 0
    c = connect()
    try:
        n = 0
        for tid in turn_ids:
            cur = c.execute(
                "UPDATE chat_turns SET in_context=1, evict_stub=NULL "
                "WHERE event_id=? AND COALESCE(in_context,1)=2", (tid,))
            n += cur.rowcount
        c.commit()
        return n
    finally:
        c.close()


def set_pinned(turn_ids, session_id, pinned=True):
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
def read_turns(turn_ids, session_id):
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
def evicted_stubs(session_id):
    """[(event_id, stub)] for every in_context=2 turn, seq order. Pure read; [] on error."""
    c = connect()
    try:
        return [(eid, stub or "[evicted from context]") for eid, stub in c.execute(
            "SELECT t.event_id, t.evict_stub FROM chat_turns t "
            "JOIN events e ON e.id=t.event_id "
            "WHERE e.session_id=? AND COALESCE(t.in_context,1)=2 "
            "ORDER BY e.seq ASC", (session_id,))]
    except Exception:
        return []
    finally:
        c.close()


def evicted_turn_ids(session_id):
    """event_ids of currently-evicted turns, seq order. Derived from evicted_stubs."""
    return [eid for eid, _ in evicted_stubs(session_id)]


def live_tool_result_ids(session_id, tool_call_ids):
    """event_ids of in-context (in_context=1), non-pinned tool_result rows whose stored
    tool_call_id is in `tool_call_ids`. Feeds the ephemeral sweep (0.7). Pure read."""
    if not tool_call_ids:
        return []
    import json as _json
    want = set(tool_call_ids)
    c = connect()
    try:
        rows = c.execute(
            "SELECT t.event_id, t.tool_calls_json FROM chat_turns t "
            "JOIN events e ON e.id=t.event_id "
            "WHERE e.session_id=? AND t.role='tool_result' "
            "AND COALESCE(t.in_context,1)=1 AND COALESCE(t.pinned,0)=0",
            (session_id,)).fetchall()
    except Exception:
        return []
    finally:
        c.close()
    out = []
    for eid, tcj in rows:
        try:
            cid = (_json.loads(tcj or "{}") or {}).get("tool_call_id")
        except Exception:
            cid = None
        if cid in want:
            out.append(eid)
    return out
