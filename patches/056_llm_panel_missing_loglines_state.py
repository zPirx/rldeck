#!/usr/bin/env python3
"""patch056: declare the missing logLines state in LLMServerTab - startServer/
stopServer referenced setLogLines (never declared) -> ReferenceError aborted the
handler before fetch(), so Start hung on 'starting' and never POSTed. Frontend-only."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAKDIR = ROOT / "docs" / ".bak"
TSX = ROOT / "frontend/src/components/LLMServerTab.tsx"

OLD = '  const [logHeight, setLogHeight]   = useState(220);\n'
NEW = ('  const [logHeight, setLogHeight]   = useState(220);\n'
       '  const [logLines, setLogLines]     = useState<string[]>([]);  // patch056: was referenced in start/stopServer but never declared\n')

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    BAKDIR.mkdir(parents=True, exist_ok=True)
    bak = BAKDIR / (TSX.name + ".pre056.bak")

    if mode == "--revert":
        if bak.exists():
            shutil.copy2(bak, TSX); print("\u2705 REVERTED LLMServerTab.tsx")
        else:
            print("\u2705 REVERTED (no .bak; nothing to do)")
        return

    if not TSX.exists():
        print("\u274c ABORT (nothing written): missing %s" % TSX); sys.exit(1)
    text = TSX.read_text()
    c = text.count(OLD)
    print("  anchor count=%d (want 1)" % c)
    if c != 1:
        print("\u274c ABORT (nothing written): anchor x%d" % c); sys.exit(1)
    if "const [logLines, setLogLines]" in text:
        print("\u274c ABORT (nothing written): logLines already declared"); sys.exit(1)
    new = text.replace(OLD, NEW, 1)

    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK")
        return

    shutil.copy2(TSX, bak)
    TSX.write_text(new)
    print("  patched LLMServerTab.tsx (.bak saved)")
    print("\u2705 APPLIED")

if __name__ == "__main__":
    main()
