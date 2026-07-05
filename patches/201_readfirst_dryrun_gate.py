#!/usr/bin/env python3
"""201: READ_FIRST - codify the two-paste dry-run gate as a HARD rule."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "docs/READ_FIRST.md"
BAK = ROOT / "docs/.bak/READ_FIRST.md.pre201.bak"
DRY = "--dry-run" in sys.argv

NOTE = """
- (HARD) TWO-PASTE DRY-RUN GATE: every patch ships as two separate blocks -
  block 1 writes the patch file + runs --dry-run only; block 2 (sent only
  after the human pastes a \U0001f50d verdict) applies + smokes. Never combine
  write+apply in one paste; the dry-run output is a human gate, not decoration.
  Anchors count-checked (abort on != expected); apply is idempotent-safe
  (rerun after success finds anchors x0 and aborts clean - expected, not a bug).
"""

def main():
    src = F.read_text()
    if "TWO-PASTE DRY-RUN GATE" in src:
        print("\u274c ABORT: rule already present"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK - will append rule to READ_FIRST.md"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, BAK)
    F.write_text(src.rstrip() + "\n" + NOTE)
    print("\u2705 APPLIED patches/201 -> READ_FIRST.md (+dry-run gate rule)")

if __name__ == "__main__":
    main()
