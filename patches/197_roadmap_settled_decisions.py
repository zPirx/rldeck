#!/usr/bin/env python3
"""197: ROADMAP_V2 s9 - bank this session's settled decisions (contract seam,
renames, ruff diet, .dev_center retirement order)."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "docs/ROADMAP_V2.md"
BAK = ROOT / "docs/.bak/ROADMAP_V2.md.pre197.bak"
DRY = "--dry-run" in sys.argv

A = "**New (checkout 192-193, H4 swap):**"
INS = """**Settled (session 196+, cross-repo direction):**
- NEXT CROSSING = contract seam: agentkern/contract/ golden fixtures (session rows,
  manifest, history_ui, tool-result shapes) run by BOTH hosts; pairs with 762 replay.
  Outranks all feature ports (the -e verified-state half-life is one craftwerk commit).
- session_start.sh 196: asserts on agentkern (fork asserts dead). SHARED agentkern
  check block -> extract to agentkern/session_check.sh, both hosts source it (owed).
- ruff diet owed: changed-files-only (git diff --name-only), drop black from
  session_start (pre-commit owns formatting) - verify stays cheap (0.6).
- RENAMES owed: READ_FIRST_CLAUDE.md -> READ_FIRST.md (match craftwerk);
  start_rldeck.sh/stop_rldeck.sh -> start.sh/stop.sh (convention: run.sh = product,
  start/stop.sh = dev servers; repo name carries identity).
- .dev_center retirement ORDER: rldeck already on .craftwerk; crowd-eye sweep ->
  THEN delete the config.py:252 + scanner.py:22 legacy fallback in agentkern.
- 194 hygiene service remains the rldeck frontier (sweeps OFF = whale risk).

**New (checkout 192-193, H4 swap):**"""

def main():
    src = F.read_text()
    n = src.count(A)
    print(f"anchor x{n}")
    if n != 1:
        print("\u274c ABORT (nothing written): anchor count != 1"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, BAK)
    F.write_text(src.replace(A, INS, 1))
    print("\u2705 APPLIED patches/197 -> ROADMAP_V2.md s9 (+13 lines)")

if __name__ == "__main__":
    main()
