#!/usr/bin/env python3
"""Maintenance: remove leftover __*smoke*__ sessions my smokes wrote into the
LIVE autopilot_store.db (global seq made them outrank 'default', so resume-most-
recent landed the live agent in a test session). Backs up the DB first. Restore
= copy the .backup_* file back. Modes: --dry-run / --apply (default)."""
import sys, os, shutil, sqlite3
from datetime import datetime
from pathlib import Path

ROOT = Path(os.environ.get("RLDECK_PROJECT_ROOT") or Path(__file__).resolve().parent.parent)
DB = ROOT / "data" / "db" / "autopilot_store.db"
CHECK = "\u2705"; GLASS = "\U0001f50d"; CROSS = "\u274c"
PAT = "%smoke%"


def main():
    mode = "dry" if "--dry-run" in sys.argv else "apply"
    if not DB.exists():
        print(f"{CROSS} ABORT: db not found at {DB}"); sys.exit(1)
    c = sqlite3.connect(str(DB))
    sids = [r[0] for r in c.execute(
        "SELECT DISTINCT session_id FROM events WHERE session_id LIKE ?", (PAT,))]
    if not sids:
        print(f"{CHECK} nothing to clean (no sessions match {PAT})"); c.close(); return
    ev = c.execute("SELECT COUNT(*) FROM events WHERE session_id LIKE ?", (PAT,)).fetchone()[0]
    ct = c.execute("SELECT COUNT(*) FROM chat_turns WHERE event_id IN "
                   "(SELECT id FROM events WHERE session_id LIKE ?)", (PAT,)).fetchone()[0]
    sm = c.execute("SELECT COUNT(*) FROM summaries WHERE event_id IN "
                   "(SELECT id FROM events WHERE session_id LIKE ?)", (PAT,)).fetchone()[0]
    print(f"   db: {DB}")
    print(f"   sessions: {sids}")
    print(f"   would delete: events={ev} chat_turns={ct} summaries={sm}")
    if mode == "dry":
        c.close(); print(f"{GLASS} DRY RUN OK (nothing written)"); return
    bak = DB.with_name(DB.name + ".backup_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    shutil.copy2(DB, bak)
    c.execute("DELETE FROM chat_turns WHERE event_id IN "
              "(SELECT id FROM events WHERE session_id LIKE ?)", (PAT,))
    c.execute("DELETE FROM summaries WHERE event_id IN "
              "(SELECT id FROM events WHERE session_id LIKE ?)", (PAT,))
    try:
        c.execute("DELETE FROM sessions WHERE session_id LIKE ?", (PAT,))
    except Exception:
        pass
    c.execute("DELETE FROM events WHERE session_id LIKE ?", (PAT,))
    c.commit(); c.close()
    print(f"   backup: {bak.name}")
    print(f"{CHECK} APPLIED (removed {len(sids)} smoke session(s); backed up to {bak.name})")


if __name__ == "__main__":
    main()
