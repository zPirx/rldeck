#!/usr/bin/env python3
"""125: chat textarea stays editable while the agent streams (only send stays gated)."""
import sys
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK    = ROOT / "docs/.bak" / "AutopilotPanel.tsx.pre125.bak"

OLD = 'disabled={!enabled || streaming || !!pendingConfirm}'
NEW = 'disabled={!enabled}'

CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"{CHECK} REVERTED {TARGET.name} from {BAK.name}")
        else:
            print(f"{CROSS} ABORT (nothing written): no .bak at {BAK}")
        return
    src = TARGET.read_text(encoding="utf-8")
    n = src.count(OLD)
    if n != 1:
        print(f"{CROSS} ABORT (nothing written): textarea-disable anchor count {n} != 1")
        return
    if mode == "--dry-run":
        print(f"{GLASS} DRY RUN OK - 1 anchor in {TARGET.name}; textarea disable -> '{NEW}' (send unchanged)")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TARGET.write_text(src.replace(OLD, NEW), encoding="utf-8")
    print(f"{CHECK} APPLIED {TARGET.name}: 1 replace - textarea editable while streaming; .bak -> {BAK.name}")

main()
