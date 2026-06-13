#!/usr/bin/env python3
"""003 - roadmap s9: correct the now-stale ruff bullet (ruff IS installed; real baseline)."""
import sys, pathlib, shutil

ROOT   = pathlib.Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs" / "ROADMAP_V1.md"
BAKDIR = ROOT / "docs" / ".bak"
BAK    = BAKDIR / "ROADMAP_V1.md.pre003.bak"

OLD = (
    "- **ruff not installed in `rldeck_gpu`** - in requirements-dev.txt but absent;\n"
    "  `pip install ruff` to enable the lint baseline. black reports ~194 files\n"
    "  needing format - reformat per-file as touched, never bulk (diff churn).\n"
)
NEW = (
    "- **Lint baseline: ruff 0.15.17, 1502 errors / 456 auto-fixable** (scoped to\n"
    "  `src apps`; full-tree `ruff check .` is slow, so session_start + work scope to\n"
    "  source). pyproject `[tool.ruff]` `select`/`ignore` likely need migrating to\n"
    "  `[tool.ruff.lint]` for ruff 0.15. black: ~194 files unformatted - reformat\n"
    "  per-file as touched, never bulk (diff churn).\n"
)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"
    if mode == "--revert":
        if BAK.exists():
            shutil.copy2(BAK, TARGET); print("\u21a9\ufe0f REVERTED docs/ROADMAP_V1.md from .bak")
        else:
            print("\u274c ABORT (nothing written): no .bak found")
        return
    if not TARGET.exists():
        print(f"\u274c ABORT (nothing written): {TARGET} not found"); return
    text = TARGET.read_text(encoding="utf-8")
    if NEW in text:
        print("\u274c ABORT (nothing written): already applied"); return
    n = text.count(OLD)
    if n != 1:
        print(f"\u274c ABORT (nothing written): anchor count {n} != 1"); return
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK (anchor x1)"); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK)
    TARGET.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
    print("\u2705 APPLIED docs/ROADMAP_V1.md (ruff bullet corrected; .bak at docs/.bak/)")

if __name__ == "__main__":
    main()
