#!/usr/bin/env python3
"""patch040: store_cleanup.context_manifest v0 - enumerate context turns + state so the agent can pick eviction targets."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TARGET = ROOT / "apps/rldeck/api/services/autopilot/store/store_cleanup.py"

BODY = r'''"""Context manifest read (manifest v0). The destructive cleanup family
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
'''

def main(argv):
    mode = argv[1] if len(argv) > 1 else "--apply"
    if mode == "--revert":
        if TARGET.exists():
            TARGET.unlink(); print("\u2705 REVERTED (removed new module): %s" % TARGET.relative_to(ROOT))
        else:
            print("\u274c ABORT (nothing written): no module to revert")
        return
    if TARGET.exists():
        print("\u274c ABORT (nothing written): %s exists - no clobber" % TARGET.relative_to(ROOT)); return
    try:
        ast.parse(BODY)
    except SyntaxError as e:
        print("\u274c ABORT (nothing written): body fails ast.parse: %s" % e); return
    lines = BODY.count("\n") + 1
    if mode == "--dry-run":
        print("\U0001f50d would create %s (%d lines), ast.parse OK" % (TARGET.relative_to(ROOT), lines))
        print("\u2705 DRY RUN OK"); return
    TARGET.write_text(BODY)
    print("\u2705 APPLIED: created %s (%d lines)" % (TARGET.relative_to(ROOT), lines))

main(sys.argv)
