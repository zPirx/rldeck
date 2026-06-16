#!/usr/bin/env python3
"""patch057: drop the 5 dead setLogLines(...) calls in LLMServerTab. useServerLog()
returns [logLines, clearLog] (no setter), so each setLogLines call threw a
ReferenceError that aborted startServer before fetch() -> Start hung on 'starting',
no POST. Line-based removal (indentation-safe). Frontend-only; Vite HMR."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAKDIR = ROOT / "docs" / ".bak"
TSX = ROOT / "frontend/src/components/LLMServerTab.tsx"
NEEDLE = "setLogLines("
EXPECT = 5

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    BAKDIR.mkdir(parents=True, exist_ok=True)
    bak = BAKDIR / (TSX.name + ".pre057.bak")

    if mode == "--revert":
        if bak.exists():
            shutil.copy2(bak, TSX); print("\u2705 REVERTED LLMServerTab.tsx")
        else:
            print("\u2705 REVERTED (no .bak; nothing to do)")
        return

    if not TSX.exists():
        print("\u274c ABORT (nothing written): missing %s" % TSX); sys.exit(1)
    lines = TSX.read_text().splitlines(keepends=True)
    hits = [i for i, l in enumerate(lines) if NEEDLE in l]
    print("  lines containing %r: %d (want %d)" % (NEEDLE, len(hits), EXPECT))
    for i in hits:
        print("    L%d: %s" % (i + 1, lines[i].strip()))
    if len(hits) != EXPECT:
        print("\u274c ABORT (nothing written): expected %d, found %d" % (EXPECT, len(hits))); sys.exit(1)

    drop = set(hits)
    new = "".join(l for i, l in enumerate(lines) if i not in drop)

    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK")
        return

    shutil.copy2(TSX, bak)
    TSX.write_text(new)
    print("  removed %d dead lines from LLMServerTab.tsx (.bak saved)" % EXPECT)
    print("\u2705 APPLIED")

if __name__ == "__main__":
    main()
