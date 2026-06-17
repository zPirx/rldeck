#!/usr/bin/env python3
"""075: rename the thinking-budget slider label 'Token Budget' -> 'Thinking Budget' (it sits under Enable Thinking; was misleading vs the context gauge)."""
import sys, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
TARGET  = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK_DIR = ROOT / "docs/.bak"
BAK     = BAK_DIR / "AutopilotPanel.tsx.pre075.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

OLD = ">Token Budget</span>"
NEW = ">Thinking Budget</span>"

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak at {BAK}"); return
        shutil.copy2(BAK, TARGET); print(f"{CHECK} REVERTED {TARGET.name}"); return

    src = TARGET.read_text()
    got = src.count(OLD)
    if got != 1:
        print(f"{CROSS} ABORT (nothing written): label anchor x{got}, expected x1"); return
    out = src.replace(OLD, NEW, 1)

    if mode == "--dry-run":
        print(f"{GLASS} dry-run: 1 anchor matched ('Token Budget' -> 'Thinking Budget')")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK); TARGET.write_text(out)
    print(f"{CHECK} APPLIED {TARGET.name}: label renamed (.bak -> {BAK.name})")

if __name__ == "__main__":
    main()
