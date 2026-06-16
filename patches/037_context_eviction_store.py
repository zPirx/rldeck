#!/usr/bin/env python3
"""patch037: port the eviction overlay (evict/restore + reads) into the spine store; verbatim minus the absent loaded-files memo."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # s14: patches/ not on sys.path under `python patches/NN.py`

TARGET = ROOT / "apps/rldeck/api/services/autopilot/store/store_files.py"

BODY = r'''"""Eviction overlay for the autopilot context spine (ported from dev-center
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
'''

def main(argv):
    mode = argv[1] if len(argv) > 1 else "--apply"
    bak = ROOT / "docs/.bak/store_files.py.pre037.bak"

    if mode == "--revert":
        if TARGET.exists():
            TARGET.unlink()
            print("\u2705 REVERTED (removed new module): %s" % TARGET.relative_to(ROOT))
        else:
            print("\u274c ABORT (nothing written): no module to revert")
        return

    if TARGET.exists():
        print("\u274c ABORT (nothing written): %s exists - no clobber" % TARGET.relative_to(ROOT))
        return
    try:
        ast.parse(BODY)
    except SyntaxError as e:
        print("\u274c ABORT (nothing written): module body fails ast.parse: %s" % e)
        return

    lines = BODY.count("\n") + 1
    if mode == "--dry-run":
        print("\U0001f50d would create %s (%d lines), ast.parse OK" % (TARGET.relative_to(ROOT), lines))
        print("\u2705 DRY RUN OK")
        return

    TARGET.write_text(BODY)
    print("\u2705 APPLIED: created %s (%d lines)" % (TARGET.relative_to(ROOT), lines))

main(sys.argv)
