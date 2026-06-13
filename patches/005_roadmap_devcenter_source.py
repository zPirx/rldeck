#!/usr/bin/env python3
"""005 - roadmap Phase 0: pin the dev-center transfer SOURCE path so it survives context loss."""
import sys, pathlib, shutil

ROOT   = pathlib.Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs" / "ROADMAP_V1.md"
BAKDIR = ROOT / "docs" / ".bak"
BAK    = BAKDIR / "ROADMAP_V1.md.pre005.bak"

ANCHOR = "audit), each adapted to rldeck, not copied:\n"
INSERT = (
    "\n"
    "**TRANSFER SOURCE (on disk): `/home/dave/Progs/dev-center`** - the live\n"
    "dev-center repo; a future session greps it directly (`docs/ROADMAP_V11.md`,\n"
    "`docs/READ_FIRST_CLAUDE.md`, `docs/concepts/*.md`, `src/dev_center/core/\n"
    "sandbox_policy.py`, `core/store_*.py`). Copy the load-bearing parts into\n"
    "`docs/dev_center_ref/` (verbatim excerpts + grep notes) so the knowledge\n"
    "survives without dev-center in context. Priority ports: context-management\n"
    "(near 1:1), the sandbox / one-gate security model, skill-system spans.\n"
)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"
    if mode == "--revert":
        if BAK.exists(): shutil.copy2(BAK, TARGET); print("\u21a9\ufe0f REVERTED docs/ROADMAP_V1.md from .bak")
        else: print("\u274c ABORT (nothing written): no .bak found")
        return
    if not TARGET.exists():
        print("\u274c ABORT (nothing written): docs/ROADMAP_V1.md not found"); return
    text = TARGET.read_text(encoding="utf-8")
    if INSERT in text:
        print("\u274c ABORT (nothing written): already applied"); return
    n = text.count(ANCHOR)
    if n != 1:
        print(f"\u274c ABORT (nothing written): anchor count {n} != 1"); return
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK (anchor x1, insert 9 lines)"); return
    BAKDIR.mkdir(parents=True, exist_ok=True); shutil.copy2(TARGET, BAK)
    TARGET.write_text(text.replace(ANCHOR, ANCHOR + INSERT, 1), encoding="utf-8")
    print("\u2705 APPLIED docs/ROADMAP_V1.md (dev-center transfer source pinned; .bak at docs/.bak/)")

if __name__ == "__main__":
    main()
