"""Autopilot spine: persistence + eviction + manifest. Isolated db only (s14).
TF-free, no live LLM, no GPU - the cheap-verify core (ROADMAP 0.6)."""
from apps.rldeck.api.services.autopilot.codec import from_llm_dict, convert_to_llm
from apps.rldeck.api.services.autopilot.store.history import (
    save_turns, load_turns, rename_session,
)
from apps.rldeck.api.services.autopilot.store.store_files import (
    evict_turns, restore_evicted,
)
from apps.rldeck.api.services.autopilot.store.store_cleanup import context_manifest


def _save(session_id, *dicts):
    save_turns([from_llm_dict(d) for d in dicts], session_id)


def _contents(session_id):
    return [m.get("content") for m in convert_to_llm(load_turns(session_id))]


def test_save_load_roundtrip(store):
    _save("s1", {"role": "user", "content": "hello"},
                {"role": "assistant", "content": "hi there"})
    assert _contents("s1") == ["hello", "hi there"]


def test_save_is_idempotent_append_only(store):
    msgs = [from_llm_dict({"role": "user", "content": "once"})]
    save_turns(msgs, "s1")
    save_turns(msgs, "s1")  # re-save SAME turns -> no duplication
    assert _contents("s1") == ["once"]


def test_seq_monotonic_and_unique(store):
    _save("s1", {"role": "user", "content": "a"})
    _save("s1", {"role": "user", "content": "b"})
    seqs = [it["seq"] for it in context_manifest("s1")]
    assert seqs == sorted(seqs)
    assert len(set(seqs)) == len(seqs)


def test_rename_session_rekeys(store):
    _save("old", {"role": "user", "content": "x"})
    rename_session("old", "new")
    assert _contents("new") == ["x"]
    assert _contents("old") == []


def test_evict_then_restore_is_verbatim(store):
    body = "line one\n\ttabbed\nUNICODE: \u00e9\u00f1"
    _save("s1", {"role": "user", "content": body})
    eid = context_manifest("s1")[0]["event_id"]

    evict_turns([eid], "s1")
    m = {it["event_id"]: it for it in context_manifest("s1")}
    assert m[eid]["state"] == "evicted" and m[eid]["in_context"] == 2

    restore_evicted([eid], "s1")
    m = {it["event_id"]: it for it in context_manifest("s1")}
    assert m[eid]["state"] == "active"
    assert _contents("s1") == [body]  # restore returns bytes verbatim


def test_manifest_dedup_points_at_lowest_seq(store):
    _save("s1", {"role": "user", "content": "same body"})
    _save("s1", {"role": "user", "content": "same body"})
    items = sorted(context_manifest("s1"), key=lambda it: it["seq"])
    assert items[0]["is_duplicate_of"] is None
    assert items[1]["is_duplicate_of"] == items[0]["event_id"]
