#!/usr/bin/env python3
"""200: start_rldeck.sh/stop_rldeck.sh -> start.sh/stop.sh + ref sweep."""
import sys, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv

SWEEP = ["docs/READ_FIRST.md", "stop_rldeck.sh", "start_rldeck.sh"]

def main():
    for f in ("start_rldeck.sh", "stop_rldeck.sh"):
        if not (ROOT / f).exists():
            print(f"\u274c ABORT: missing {f}"); sys.exit(1)
    hits = {}
    for f in SWEEP:
        n = (ROOT / f).read_text().count("start_rldeck") + (ROOT / f).read_text().count("stop_rldeck")
        if n: hits[f] = n
    total = sum(hits.values())
    print(f"files: {len(hits)}  rewrites: {total}")
    for f, n in hits.items(): print(f"  {n:3}  {f}")
    if total < 9:
        print(f"\u274c ABORT (nothing written): expected >=9, found {total}"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK"); return
    for f in hits:
        p = ROOT / f
        p.write_text(p.read_text().replace("start_rldeck.sh", "start.sh")
                                  .replace("stop_rldeck.sh", "stop.sh")
                                  .replace("start_rldeck", "start")
                                  .replace("stop_rldeck", "stop"))
    subprocess.run(["git", "mv", "start_rldeck.sh", "start.sh"], cwd=ROOT, check=True)
    subprocess.run(["git", "mv", "stop_rldeck.sh", "stop.sh"], cwd=ROOT, check=True)
    print(f"\u2705 APPLIED patches/200: git mv x2 + {total} refs swept")

if __name__ == "__main__":
    main()
