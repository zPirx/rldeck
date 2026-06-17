#!/usr/bin/env python3
"""078: restore session context via load_active_context (folded, summaries-aware) not load_turns (raw) - so the fold is durable across restart AND /history carries the summary marker the chat container needs."""
import sys, ast, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
TARGET  = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
BAK_DIR = ROOT / "docs/.bak"
BAK     = BAK_DIR / "autopilot_manager.py.pre078.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

OLD = "                self._session_history = convert_to_llm(load_turns(self._session_id))"
NEW = (
    "                from apps.rldeck.api.services.autopilot.store.store_compaction import load_active_context as _lac\n"
    "                self._session_history = convert_to_llm(_lac(self._session_id))"
)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak at {BAK}"); return
        shutil.copy2(BAK, TARGET); print(f"{CHECK} REVERTED {TARGET.name}"); return

    src = TARGET.read_text()
    got = src.count(OLD)
    if got != 1:
        print(f"{CROSS} ABORT (nothing written): restore anchor x{got}, expected x1"); return
    out = src.replace(OLD, NEW, 1)
    try:
        ast.parse(out)
    except SyntaxError as e:
        print(f"{CROSS} ABORT (nothing written): ast.parse: {e}"); return

    if mode == "--dry-run":
        print(f"{GLASS} dry-run: 1 anchor matched, ast.parse OK (load_turns -> load_active_context)")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK); TARGET.write_text(out)
    print(f"{CHECK} APPLIED {TARGET.name}: restore now uses the assembler (.bak -> {BAK.name})")

if __name__ == "__main__":
    main()
