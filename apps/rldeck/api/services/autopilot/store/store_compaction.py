"""Compaction store layer (ported subset of dev-center store_compaction.py,
patch030): the assembler load_active_context (folded [summary][recent raw]
shape, 528/530 orphan-heal) + save_compaction_summary (the summary writer).
active_restore_ceiling STUBBED to None (no snapshot/restore system yet).
rollup/snapshots/manifest/folded-range deferred. The driver that CALLS these
is patch031. System reduction is overlay, never mutation (ROADMAP 0.2): folds
set in_context=0; summaries are appended."""
import json as _json
from apps.rldeck.api.services.autopilot.store.store_db import (
    connect, next_seq, _now, _message_from_row,
)
from apps.rldeck.api.services.autopilot.agent_types import CompactionMessage


def active_restore_ceiling(session_id):
    """patch030 stub: no snapshot/restore system yet, so there is never a
    restore ceiling. None => load_active_context reads the full seq range.
    Replace when restore_snapshot lands."""
    return None


def save_compaction_summary(comp_msg, covers_from_seq, covers_to_seq,
                            session_id, level=1, supersedes=None):
    """Persist a summary into `summaries` (level-aware). Spine event
    (stream='chat', type='compaction' for L1, 'checkpoint' L>=2) + a summaries
    row with the covered seq range + in_context=1. Idempotent on the message
    id. Returns the summary's seq."""
    c = connect()
    try:
        mid = getattr(comp_msg, "id", None)
        if not mid:
            import uuid as _uuid
            mid = str(_uuid.uuid4())
        if covers_from_seq is None:
            covers_from_seq = getattr(comp_msg, "covers_from_seq", None)
        if covers_to_seq is None:
            covers_to_seq = getattr(comp_msg, "covers_to_seq", None)
        ev_type = "compaction" if level < 2 else "checkpoint"
        existing = c.execute(
            "SELECT 1 FROM summaries WHERE event_id=?", (mid,)).fetchone()
        body = getattr(comp_msg, "summary", "") or ""
        if existing:
            _sup_json = _json.dumps(list(supersedes)) if supersedes else None
            c.execute(
                "UPDATE summaries SET body=?, covers_from_seq=?, "
                "covers_to_seq=?, level=?, supersedes_json=COALESCE(?, supersedes_json) "
                "WHERE event_id=?",
                (body, covers_from_seq, covers_to_seq, level, _sup_json, mid))
            seq = c.execute("SELECT seq FROM events WHERE id=?",
                            (mid,)).fetchone()[0]
        else:
            seq = next_seq(c)
            c.execute(
                "INSERT INTO events(id, ts, seq, stream, type, session_id) "
                "VALUES (?,?,?,?,?,?)",
                (mid, _now(), seq, "chat", ev_type, session_id))
            _sup_json = _json.dumps(list(supersedes)) if supersedes else None
            c.execute(
                "INSERT INTO summaries(event_id, stream, level, "
                "covers_from_seq, covers_to_seq, body, supersedes_json, "
                "in_context) VALUES (?,?,?,?,?,?,?,1)",
                (mid, "chat", level, covers_from_seq, covers_to_seq,
                 body, _sup_json))
        c.commit()
        return seq
    finally:
        c.close()


def _summary_message_from_row(event_id, body, level,
                              covers_from_seq=None, covers_to_seq=None):
    """Rebuild a CompactionMessage carrying its covered range."""
    return CompactionMessage(summary=body or "", id=event_id,
                             covers_from_seq=covers_from_seq,
                             covers_to_seq=covers_to_seq, level=level or 1)


def history_ui(session_id):
    """UI projection of the active timeline: raw in-context turns + standing
    summaries (FULL body) tagged with kind + covered seq range, seq-ordered
    (summary at covers_from_seq-0.5, its real position). Folded raw (in_context=0)
    is omitted - it lives behind the container's 'show original'. Read-only;
    mirrors load_active_context's visibility rules but emits dicts with seq+kind
    for the chat render (the LLM path keeps using load_active_context)."""
    c = connect()
    try:
        rows = c.execute(
            "SELECT t.event_id, t.role, t.content, COALESCE(t.in_context,1), "
            "       COALESCE(t.pinned,0), e.seq, t.evict_stub, "
            "       t.thinking, t.tool_calls_json, COALESCE(t.token_count,0) "
            "FROM chat_turns t JOIN events e ON e.id = t.event_id "
            "WHERE e.session_id = ? AND t.status = 'active' "
            "ORDER BY e.seq ASC", (session_id,)).fetchall()
        out = []
        for (tid, role, content, in_ctx, pinned, seq, stub, thinking, tcj, tok) in rows:
            if role == "compaction":
                continue
            if in_ctx == 0 and not pinned:
                continue
            _kind = "tool" if role == "tool_result" else role
            if in_ctx == 2 and not pinned:
                content = _kind
            _state = "folded" if in_ctx == 0 else ("evicted" if in_ctx == 2 else "live")
            _prev = (content or "")[:80]
            _entry = {"seq": float(seq), "kind": "turn",
                      "role": role, "content": content or "",
                      "event_id": tid, "pinned": bool(pinned),
                      "in_context": in_ctx, "state": _state,
                      "preview": _prev, "thinking": thinking or "",
                      "token_count": int(tok or 0)}
            if role == "assistant":
                _calls = []
                try:
                    import json as _j
                    for _d in (_j.loads(tcj or "[]") or []):
                        _calls.append({"id": _d.get("id", ""), "name": _d.get("name", ""),
                                       "args": _d.get("args", {}) or {}})
                except Exception:
                    _calls = []
                _entry["tool_calls"] = _calls
            elif role == "tool_result":
                try:
                    import json as _j
                    _p = _j.loads(tcj or "{}") or {}
                except Exception:
                    _p = {}
                _entry["tool_call_id"] = _p.get("tool_call_id", "")
                _entry["is_error"] = bool(_p.get("is_error", False))
            out.append(_entry)
        srows = c.execute(
            "SELECT s.event_id, s.body, s.level, s.covers_from_seq, "
            "       s.covers_to_seq, COALESCE(s.in_context,1), e.seq "
            "FROM summaries s JOIN events e ON e.id = s.event_id "
            "WHERE e.session_id = ? AND e.stream = 'chat' "
            "ORDER BY e.seq ASC", (session_id,)).fetchall()
        for (sid_, body, level, cf, ct, in_ctx, seq) in srows:
            if in_ctx == 0:
                continue
            sort_key = (cf - 0.5) if cf is not None else float(seq)
            _ft = c.execute(
                "SELECT COALESCE(SUM(LENGTH(t.content)),0) "
                "FROM chat_turns t JOIN events e ON e.id = t.event_id "
                "WHERE e.session_id = ? AND e.seq BETWEEN ? AND ? "
                "AND COALESCE(t.in_context,1) = 0",
                (session_id, cf if cf is not None else -1,
                 ct if ct is not None else (1 << 62))).fetchone()[0]
            _title = None
            _b = body or ""
            _parts = _b.split("\n", 1)
            if _parts and _parts[0].strip().upper().startswith("TITLE:"):
                _title = _parts[0].split(":", 1)[1].strip()
                _b = _parts[1].lstrip("\n") if len(_parts) > 1 else ""
            out.append({"seq": sort_key, "kind": "compaction",
                        "role": "compaction", "content": _b,
                        "title": _title,
                        "covers_from_seq": cf, "covers_to_seq": ct,
                        "level": level,
                        "folded_tokens": int(_ft or 0) // 4,
                        "summary_tokens": len(_b) // 4})
        out.sort(key=lambda x: x["seq"])
        return out
    except Exception:
        return []
    finally:
        c.close()


def load_folded_range(session_id, from_seq, to_seq):
    """VISUAL-EXPAND read: the raw turns a compaction folded (in_context=0)
    within [from_seq, to_seq], as UI dicts (seq/role/content). Pure read, no
    context cost; never raises -> [] so the UI shows 'nothing to expand'."""
    if from_seq is None and to_seq is None:
        return []
    c = connect()
    try:
        lo = from_seq if from_seq is not None else -1
        hi = to_seq if to_seq is not None else (1 << 62)
        rows = c.execute(
            "SELECT t.role, t.content, e.seq "
            "FROM chat_turns t JOIN events e ON e.id = t.event_id "
            "WHERE e.session_id = ? AND e.seq BETWEEN ? AND ? "
            "AND COALESCE(t.in_context,1) = 0 "
            "ORDER BY e.seq ASC", (session_id, lo, hi)).fetchall()
        return [{"seq": r[2], "role": r[0], "content": r[1] or ""} for r in rows]
    except Exception:
        return []
    finally:
        c.close()


def load_active_context(session_id, include_hidden=False, max_seq=None):
    """THE assembler. Rebuild the live conversation honoring both axes: skip
    status!='active' (hide/drop), skip in_context=0 folded raw (unless pinned),
    emit in_context=2 evicted as their stub, emit summaries in seq order at
    covers_from_seq-0.5. Heals split call/result pairs (528/530) so the LLM
    context stays well-formed after a fold. Returns [summary][recent raw];
    with include_hidden also returns the hidden-id set."""
    if max_seq is None:
        max_seq = active_restore_ceiling(session_id)
    c = connect()
    try:
        rows = c.execute(
            "SELECT t.event_id, t.role, t.content, t.thinking, "
            "       t.tool_calls_json, t.details, t.status, "
            "       COALESCE(t.in_context, 1), COALESCE(t.pinned, 0), e.seq, "
            "       t.evict_stub "
            "FROM chat_turns t JOIN events e ON e.id = t.event_id "
            "WHERE e.session_id = ? AND t.status IN ('active','hidden') "
            + ("AND e.seq <= ? " if max_seq is not None else "") +
            "ORDER BY e.seq ASC",
            ((session_id, max_seq) if max_seq is not None else (session_id,))).fetchall()
        _hidden_ids = set()
        if not include_hidden:
            rows = [r for r in rows if r[6] == 'active']
        else:
            _hidden_ids = {r[0] for r in rows if r[6] == 'hidden'}
        ordered = []
        for (tid, role, content, thinking, tcj, details,
             status, in_ctx, pinned, seq, evict_stub) in rows:
            if role == "compaction":
                continue
            if in_ctx == 0 and not pinned:
                continue
            if in_ctx == 2 and not pinned:
                _stub = evict_stub or "[evicted from context]"
                ordered.append((float(seq), _message_from_row(
                    tid, role, _stub, None, tcj, details)))
                continue
            ordered.append((float(seq), _message_from_row(
                tid, role, content, thinking, tcj, details)))

        srows = c.execute(
            "SELECT s.event_id, s.body, s.level, s.covers_from_seq, "
            "       COALESCE(s.in_context, 1), e.seq "
            "FROM summaries s JOIN events e ON e.id = s.event_id "
            "WHERE e.session_id = ? AND e.stream = 'chat' "
            "ORDER BY e.seq ASC", (session_id,)).fetchall()
        for (sid_, body, level, cf, in_ctx, seq) in srows:
            if in_ctx == 0:
                continue
            sort_key = (cf - 0.5) if cf is not None else float(seq)
            _ct = c.execute(
                "SELECT covers_to_seq FROM summaries WHERE event_id=?",
                (sid_,)).fetchone()
            _ctv = _ct[0] if _ct else None
            ordered.append((sort_key, _summary_message_from_row(
                sid_, body, level, covers_from_seq=cf, covers_to_seq=_ctv)))

        ordered.sort(key=lambda x: x[0])
        _msgs = [m for _, m in ordered]
        _res528 = {getattr(m, "tool_call_id", None) for m in _msgs}
        _healed = []
        for m in _msgs:
            tcs = getattr(m, "tool_calls", None)
            if tcs:
                kept = [tc for tc in tcs if tc.id in _res528]
                if len(kept) != len(tcs):
                    m.tool_calls = kept
                    if not kept and not (getattr(m, "content", "") or "").strip():
                        continue
            _healed.append(m)
        _msgs = _healed
        _calls530 = {tc.id for m in _msgs
                     for tc in (getattr(m, "tool_calls", None) or [])}
        _msgs = [m for m in _msgs
                 if not getattr(m, "tool_call_id", None)
                 or m.tool_call_id in _calls530]
        if include_hidden:
            return _msgs, _hidden_ids
        return _msgs
    finally:
        c.close()


async def compact_messages(messages, summarize, session_id,
                           keep_recent_tokens=20000, keep_head_turns=2, choose_keep_from=None):
    """patch031a: fold messages[:cut] into ONE level-1 summary segment,
    persist it, mark the folded raw out of context, return [summary]+tail.
    `summarize` is an async callable (text)->str (injected: adapter-agnostic +
    testable). Segmented (no telephone game): prior CompactionMessages stand and
    are never re-summarized. NON-destructive: rows stay; only in_context flips.
    Returns the new message list (unchanged on a no-op)."""
    from apps.rldeck.api.services.autopilot.context.compaction import (
        find_cut_point, resolve_effective_cut, serialize_conversation, extract_file_ops,
    )
    from apps.rldeck.api.services.autopilot.agent_types import CompactionMessage
    from apps.rldeck.api.services.autopilot.store.history import mark_out_of_context

    cut_idx = find_cut_point(messages, keep_recent_tokens, keep_head_turns)
    if cut_idx <= 0:
        return messages
    if choose_keep_from is not None:
        try:
            _proposed = await choose_keep_from(messages, cut_idx)
        except Exception:
            _proposed = None
        cut_idx = resolve_effective_cut(messages, cut_idx, _proposed)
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
