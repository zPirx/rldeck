#!/usr/bin/env python3
"""199: docs/READ_FIRST_CLAUDE.md -> docs/READ_FIRST.md (match craftwerk) + live-ref sweep."""
import sys, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv

LIVE = [
    "docs/ROADMAP_V2.md",
    "docs/READ_FIRST_CLAUDE.md",
    "docs/concepts/experiment-intelligence.md",
    "docs/concepts/context-management.md",
    "docs/AUTOPILOT_PORT_PLAN.md",
    "session_start.sh",
]

def main():
    hits = {}
    for f in LIVE:
        p = ROOT / f
        if not p.exists():
            print(f"\u274c ABORT: missing {f}"); sys.exit(1)
        n = p.read_text().count("READ_FIRST_CLAUDE")
        if n: hits[f] = n
    total = sum(hits.values())
    print(f"files: {len(hits)}  rewrites: {total}")
    for f, n in hits.items(): print(f"  {n:3}  {f}")
    if total < 8:
        print(f"\u274c ABORT (nothing written): expected >=8, found {total}"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK"); return
    for f in hits:
        p = ROOT / f
        p.write_text(p.read_text().replace("READ_FIRST_CLAUDE", "READ_FIRST"))
    subprocess.run(["git", "mv", "docs/READ_FIRST_CLAUDE.md", "docs/READ_FIRST.md"],
                   cwd=ROOT, check=True)
    print(f"\u2705 APPLIED patches/199: git mv + {total} refs swept in {len(hits)} files")

if __name__ == "__main__":
    main()
