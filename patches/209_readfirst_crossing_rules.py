#!/usr/bin/env python3
"""209: READ_FIRST (rldeck) - crossing checklist + 2 session scars."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "docs/READ_FIRST.md"
BAK = ROOT / "docs/.bak/READ_FIRST.md.pre209.bak"
DRY = "--dry-run" in sys.argv

ADD = """
- (HARD) CROSS-REPO CROSSING CHECKLIST: before ANY agentkern edit - (1) which
  hosts are live right now, (2) consumer grep in BOTH trees for every touched
  symbol/shape, (3) contract+replay suites both hosts (once they exist),
  (4) upstream review rides the same crossing (never batch-blind).
- session_start.sh has interactive pause() - run it in a REAL terminal;
  a heredoc eats its stdin (stalls silently).
- Standalone store probes: export AGENTKERN_DB_PATH + activate rldeck_gpu
  FIRST - the default resolver hits the wrong store (empty-result lie).
"""

def main():
    src = F.read_text()
    if "CROSS-REPO CROSSING CHECKLIST" in src:
        print("\u274c ABORT: already present"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK - append 3 rules"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, BAK)
    F.write_text(src.rstrip() + "\n" + ADD)
    print("\u2705 APPLIED patches/209 -> READ_FIRST.md (+crossing checklist, +2 scars)")

if __name__ == "__main__":
    main()
