#!/usr/bin/env python3
"""Add GET /api/autopilot/summaries over a new list_summaries read (Compactions section)."""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NN = "053"
BAK_DIR = ROOT / "docs/.bak"
CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"

SUMMARIES_FUNC = '''def list_summaries(session_id):
    # Compactions panel read: segmented-compaction summaries for a session.
    # Pure read, never raises. Excludes in_context (absent from CREATE TABLE - s9).
    c = connect()
    try:
        rows = c.execute(
            "SELECT s.event_id, s.level, s.covers_from_seq, s.covers_to_seq, s.body "
            "FROM summaries s JOIN events e ON e.id = s.event_id "
            "WHERE e.session_id = ? AND e.stream = 'chat' "
            "ORDER BY s.covers_from_seq ASC", (session_id,)).fetchall()
    except Exception:
        return []
    finally:
        c.close()
    items = []
    for eid, level, cf, ct, body in rows:
        b = body or ""
        prev = b.strip().replace(chr(10), " ")[:160]
        items.append({
            "event_id": eid, "level": level,
            "covers_from_seq": cf, "covers_to_seq": ct,
            "preview": prev, "length": len(b),
        })
    return items


'''

MGR_METHOD = '''
    def get_summaries(self) -> List[Dict[str, Any]]:
        """Public read for GET /api/autopilot/summaries (Compactions section)."""
        from apps.rldeck.api.services.autopilot.store.store_cleanup import list_summaries
        return list_summaries(self._session_id)
'''

ROUTE = '''


@router.get("/summaries")
async def get_summaries():
    """Compaction summaries for the active session (Compactions panel section)."""
    return {"items": get_manager().get_summaries()}'''

EDITS = {
    "apps/rldeck/api/services/autopilot/store/store_cleanup.py": [
        ("def context_manifest(session_id):",
         SUMMARIES_FUNC + "def context_manifest(session_id):",
         "list_summaries above context_manifest"),
    ],
    "apps/rldeck/api/services/autopilot_manager.py": [
        ("        return context_manifest(self._session_id)\n",
         "        return context_manifest(self._session_id)\n" + MGR_METHOD,
         "get_summaries after get_context_manifest"),
    ],
    "apps/rldeck/api/routers/autopilot.py": [
        ('    return {"items": get_manager().get_context_manifest()}',
         '    return {"items": get_manager().get_context_manifest()}' + ROUTE,
         "/summaries route after /manifest"),
    ],
}

GUARDS = {
    "apps/rldeck/api/services/autopilot/store/store_cleanup.py": "def list_summaries",
    "apps/rldeck/api/services/autopilot_manager.py": "def get_summaries",
    "apps/rldeck/api/routers/autopilot.py": 'get_manager().get_summaries()',
}


def bak(rel):
    return BAK_DIR / (Path(rel).name + f".pre{NN}.bak")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"

    if mode == "--revert":
        n = 0
        for rel in EDITS:
            b = bak(rel)
            if b.exists():
                (ROOT / rel).write_text(b.read_text(encoding="utf-8"), encoding="utf-8")
                n += 1
        print(f"{CHECK} REVERTED {n} file(s) from .bak")
        return

    plans = []
    for rel, edits in EDITS.items():
        tgt = ROOT / rel
        if not tgt.exists():
            print(f"{CROSS} ABORT (nothing written): missing {rel}")
            return
        text = tgt.read_text(encoding="utf-8")
        if GUARDS[rel] in text:
            print(f"{CROSS} ABORT (nothing written): {Path(rel).name} already has the change (idempotency)")
            return
        new_text = text
        for old, new, label in edits:
            cnt = new_text.count(old)
            if cnt != 1:
                print(f"{CROSS} ABORT (nothing written): anchor '{label}' matched {cnt}x (expected 1)")
                return
            new_text = new_text.replace(old, new, 1)
        try:
            ast.parse(new_text)
        except SyntaxError as e:
            print(f"{CROSS} ABORT (nothing written): {Path(rel).name} would not parse: {e}")
            return
        plans.append((tgt, text, new_text))

    if mode == "--dry-run":
        print(f"{GLASS} {CHECK} DRY RUN OK - {len(plans)} files, all anchors 1x, all ast.parse clean; no write")
        return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    for tgt, old, new in plans:
        bak(str(tgt.relative_to(ROOT))).write_text(old, encoding="utf-8")
        tgt.write_text(new, encoding="utf-8")
    print(f"{CHECK} APPLIED {len(plans)} files (list_summaries + get_summaries + /summaries route)")


if __name__ == "__main__":
    main()
