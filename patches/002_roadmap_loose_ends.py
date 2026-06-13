#!/usr/bin/env python3
"""002 - roadmap s9: log PyO3/py3.14, the interactive_trainer syntax error, ruff-missing."""
import sys, pathlib, shutil

ROOT   = pathlib.Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs" / "ROADMAP_V1.md"
BAKDIR = ROOT / "docs" / ".bak"
BAK    = BAKDIR / "ROADMAP_V1.md.pre002.bak"

ANCHOR = "- `build/` orphan dev-center files still on disk (gitignored) - `rm -rf build` when ready.\n"
INSERT = (
    "- **[BUG] `src/training/interactive_trainer.py` syntax error** - black reports\n"
    "  \"Cannot parse: 90:4\"; the module cannot import, so anything touching the\n"
    "  interactive/live trainer is broken. Fix in Phase 1 (sooner if on a hot path).\n"
    "- **PyO3 0.21 vs Python 3.14 build mismatch** - `cargo check` / `maturin develop`\n"
    "  fail (PyO3 0.21 maxes at 3.12); the running `.so` is a prior build. Upgrade\n"
    "  PyO3 (>=0.22 supports 3.13+) or pin the env python before the Rust engine\n"
    "  can be rebuilt. (G4 / portability.)\n"
    "- **ruff not installed in `rldeck_gpu`** - in requirements-dev.txt but absent;\n"
    "  `pip install ruff` to enable the lint baseline. black reports ~194 files\n"
    "  needing format - reformat per-file as touched, never bulk (diff churn).\n"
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
    n = text.count(ANCHOR)
    if n != 1:
        print(f"\u274c ABORT (nothing written): anchor count {n} != 1"); return
    if INSERT in text:
        print("\u274c ABORT (nothing written): already applied"); return
    new = text.replace(ANCHOR, INSERT + ANCHOR, 1)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK (anchor x1, insert 9 lines)"); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK)
    TARGET.write_text(new, encoding="utf-8")
    print("\u2705 APPLIED docs/ROADMAP_V1.md (+9 lines; .bak at docs/.bak/)")

if __name__ == "__main__":
    main()
