#!/usr/bin/env python3
"""201b: sharpen the dry-run gate rule - block 2 = apply + smoke (+ commit) bundled."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "docs/READ_FIRST.md"
BAK = ROOT / "docs/.bak/READ_FIRST.md.pre201b.bak"
DRY = "--dry-run" in sys.argv

OLD = """  after the human pastes a \U0001f50d verdict) applies + smokes."""
NEW = """  after the human pastes a \U0001f50d verdict) BUNDLES apply + smoke in ONE
  paste - a countable verification (syntax check, residual grep wc -l,
  invoke-assert) always rides the apply so a failed apply cannot pass
  silently; the commit joins the same block only when the smoke is
  deterministic (pure renames/doc edits), else commit is its own paste
  after the human confirms the smoke."""

def main():
    src = F.read_text()
    n = src.count(OLD)
    print(f"anchor x{n}")
    if n != 1:
        print("\u274c ABORT (nothing written): anchor count != 1"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, BAK)
    F.write_text(src.replace(OLD, NEW, 1))
    print("\u2705 APPLIED patches/201b -> READ_FIRST.md (apply-block sharpened)")

if __name__ == "__main__":
    main()
