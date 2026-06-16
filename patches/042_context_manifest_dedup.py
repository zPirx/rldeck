#!/usr/bin/env python3
"""patch042: enrich context_manifest with is_duplicate_of (exact len+sha1 -> lowest-seq, deterministic) per the dev-center spec."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TARGET = ROOT / "apps/rldeck/api/services/autopilot/store/store_cleanup.py"
BAK = ROOT / "docs/.bak/store_cleanup.py.pre042.bak"

BODY = r'''"""Context manifest read (manifest v0 + dedup). The destructive cleanup family
(drop/delete) is deferred - it needs set_turn_status_range, still unported (s9).
This file holds only the pure-read manifest for now. One-way dep on the spine."""
import hashlib
from apps.rldeck.api.services.autopilot.store.store_db import connect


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
            "       COALESCE(t.pinned,0), t.status, t.evict_stub, t.content "
            "FROM chat_turns t JOIN events e ON e.id=t.event_id "
            "WHERE e.session_id=? AND t.role != 'compaction' "
            "ORDER BY e.seq ASC", (session_id,)).fetchall()
    except Exception:
        return []
    finally:
        c.close()
    items = []
    seen = {}  # (len, sha1) -> lowest-seq event_id with that exact body
    for eid, seq, role, in_ctx, pinned, status, stub, content in rows:
        state = "active" if in_ctx == 1 else ("evicted" if in_ctx == 2 else "folded")
        body = content or ""
        try:
            prev = body.strip().replace("\n", " ")[:80]
        except Exception:
            prev = ""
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
            "evict_stub": stub, "preview": prev, "is_duplicate_of": dup_of,
        })
    return items
'''

def main(argv):
    mode = argv[1] if len(argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text()); print("\u2705 REVERTED from %s" % BAK.name)
        else:
            print("\u274c ABORT (nothing written): no .bak")
        return
    if not TARGET.exists():
        print("\u274c ABORT (nothing written): %s missing (run patch 040 first)" % TARGET.relative_to(ROOT)); return
    try:
        ast.parse(BODY)
    except SyntaxError as e:
        print("\u274c ABORT (nothing written): body fails ast.parse: %s" % e); return
    src = TARGET.read_text()
    if "is_duplicate_of" in src:
        print("\u274c ABORT (nothing written): is_duplicate_of already present - idempotent stop"); return
    delta = (BODY.count("\n") + 1) - (src.count("\n") + 1)
    if mode == "--dry-run":
        print("\U0001f50d would rewrite %s (+%d lines), ast.parse OK" % (TARGET.relative_to(ROOT), delta))
        print("\u2705 DRY RUN OK"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); TARGET.write_text(BODY)
    print("\u2705 APPLIED: context_manifest + is_duplicate_of; .bak -> %s" % BAK.name)

main(sys.argv)
