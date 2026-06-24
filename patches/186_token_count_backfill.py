#!/usr/bin/env python3
"""One-off: backfill chat_turns.token_count where NULL (pre-129 folds) so list_summaries.folded_tokens stops reporting '?'. Mutates the DB, not source. (gotcha: respects RLDECK_PROJECT_ROOT for isolated stores.)"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))  # s14: patches/ is on sys.path, not repo root

from apps.rldeck.api.services.autopilot.store.store_db import connect, db_path
from apps.rldeck.api.services.autopilot.context.tokenizer import count_text

CHECK = "\u2705"   # green check
CROSS = "\u274c"   # red cross
GLASS = "\U0001f50d"  # magnifying glass


def main():
    dry = "--dry-run" in sys.argv
    c = connect()
    try:
        rows = c.execute(
            "SELECT event_id, content FROM chat_turns WHERE token_count IS NULL"
        ).fetchall()
        n = len(rows)

        if n == 0:
            print(f"{CHECK} nothing to backfill: 0 NULL token_count rows in {db_path().name}")
            return

        if dry:
            sample = sum(count_text(r[1] or "") for r in rows[:5])
            print(f"{GLASS} DRY RUN OK {CHECK}  {n} NULL rows in {db_path().name}; "
                  f"first-5 token sum = {sample} (nothing written)")
            return

        for event_id, content in rows:
            c.execute(
                "UPDATE chat_turns SET token_count=? WHERE event_id=? AND token_count IS NULL",
                (count_text(content or ""), event_id),
            )
        c.commit()
        remaining = c.execute(
            "SELECT COUNT(*) FROM chat_turns WHERE token_count IS NULL"
        ).fetchone()[0]
        print(f"APPLIED {CHECK}  backfilled {n} rows in {db_path().name}; NULL remaining = {remaining}")
    finally:
        c.close()


if __name__ == "__main__":
    main()
