#!/usr/bin/env python3
"""Patch 024 (Option 1): unify autopilot save/load onto the spine.
history.rename_session (re-key events); manager.save_current_session_as;
routes /session{,/save,/load} -> spine. Old JSON save/load methods kept as export-only."""
import sys, ast
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
CHK="\u2713"; DRY="--dry-run" in sys.argv; REV="--revert" in sys.argv
def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)
HIST = ROOT/"apps/rldeck/api/services/autopilot/store/history.py"
MGR  = ROOT/"apps/rldeck/api/services/autopilot_manager.py"
RTR  = ROOT/"apps/rldeck/api/routers/autopilot.py"
BAKD = ROOT/"docs/.bak"
JOBS = [
    (HIST, BAKD/"history.py.pre024.bak", [
        ("def list_sessions():\n",
         "def rename_session(old_id, new_id):\n"
         "    \"\"\"Re-key all events old_id -> new_id (append-only: turns preserved,\n"
         "    only their session_id changes). Returns rows moved.\"\"\"\n"
         "    c = connect()\n"
         "    try:\n"
         "        cur = c.execute(\"UPDATE events SET session_id=? WHERE session_id=?\", (new_id, old_id))\n"
         "        c.commit()\n"
         "        return cur.rowcount\n"
         "    finally:\n"
         "        c.close()\n"
         "\n\n"
         "def list_sessions():\n"),
    ]),
    (MGR, BAKD/"autopilot_manager.py.pre024.bak", [
        ("    save_turns, load_turns, list_sessions as _store_list_sessions,\n",
         "    save_turns, load_turns, rename_session, list_sessions as _store_list_sessions,\n"),
        ("    def save_session(self, name: Optional[str] = None) -> str:\n",
         "    def save_current_session_as(self, name: str) -> str:\n"
         "        \"\"\"Option 1: name the live spine session (re-key its turns).\"\"\"\n"
         "        name = (name or \"\").strip() or self._session_id\n"
         "        if name != self._session_id:\n"
         "            rename_session(self._session_id, name)\n"
         "            self._session_id = name\n"
         "        return name\n"
         "\n"
         "    def save_session(self, name: Optional[str] = None) -> str:\n"),
    ]),
    (RTR, BAKD/"autopilot.py.pre024.bak", [
        ("    return {\"sessions\": get_manager().list_sessions()}\n",
         "    return {\"sessions\": [{\"name\": s, \"modified\": \"\"} for s in get_manager().list_store_sessions()]}\n"),
        ("    path = get_manager().save_session(req.name)\n",
         "    path = get_manager().save_current_session_as(req.name)\n"),
        ("    history = get_manager().load_session(req.name)\n",
         "    history = get_manager().load_store_session(req.name)\n"),
    ]),
]
if REV:
    done=[]
    for tgt, bak, _ in JOBS:
        if bak.exists(): tgt.write_text(bak.read_text(encoding="utf-8"), encoding="utf-8"); done.append(tgt.name)
    print("REVERTED - restored: %s" % (", ".join(done) or "nothing")); sys.exit(0)
staged=[]
for tgt, bak, edits in JOBS:
    if not tgt.exists(): abort("missing %s" % tgt)
    s = tgt.read_text(encoding="utf-8")
    for old, new in edits:
        n = s.count(old)
        if n != 1: abort("%s anchor x%d (want 1): %r" % (tgt.name, n, old[:48]))
        s = s.replace(old, new, 1)
    try: ast.parse(s)
    except SyntaxError as e: abort("ast.parse %s: %s" % (tgt.name, e))
    staged.append((tgt, bak, s))
if DRY:
    for tgt,_,_ in staged: print("would edit %s" % tgt.relative_to(ROOT))
    print(CHK + " DRY RUN OK"); sys.exit(0)
BAKD.mkdir(parents=True, exist_ok=True)
for tgt, bak, s in staged:
    bak.write_text(tgt.read_text(encoding="utf-8"), encoding="utf-8")
    tgt.write_text(s, encoding="utf-8")
print("APPLIED - Option1: rename_session + save_current_session_as + 3 routes (3 files)")
