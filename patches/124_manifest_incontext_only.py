#!/usr/bin/env python3
"""124: context_manifest agent tool returns only in-context turns; folded history dumped ~15k tok/call (ROADMAP 0.7)."""
import sys, ast, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TARGET = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
BAK = ROOT / "docs/.bak" / (TARGET.name + ".pre124.bak")

OLD = '        return {"items": context_manifest(self._session_id)}'
NEW = (
    '        # 124: agent acts only on in-context turns (active/evicted); folded\n'
    '        # turns are already summarized away. Returning the full folded history\n'
    '        # dumped ~15k tokens into context on every call (ROADMAP 0.7).\n'
    '        items = [it for it in context_manifest(self._session_id)\n'
    '                 if it.get("in_context", 1) != 0]\n'
    '        return {"items": items, "folded_omitted": True}'
)
GLASS, OK, X = "\N{LEFT-POINTING MAGNIFYING GLASS}", "\N{WHITE HEAVY CHECK MARK}", "\N{CROSS MARK}"

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print(f"{X} ABORT (nothing written): no backup {BAK.name}"); return
        shutil.copy2(BAK, TARGET); print(f"{OK} REVERTED {TARGET.name}"); return
    text = TARGET.read_text()
    n = text.count(OLD)
    if n != 1:
        print(f"{X} ABORT (nothing written): anchor count={n} (expected 1)"); return
    new_text = text.replace(OLD, NEW)
    try:
        ast.parse(new_text)
    except SyntaxError as e:
        print(f"{X} ABORT (nothing written): ast.parse failed: {e}"); return
    if mode == "--dry-run":
        print(f"anchor matches: {n}; replacing 1 line -> {NEW.count(chr(10))+1} lines")
        print(f"{GLASS} DRY RUN OK"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK)
    TARGET.write_text(new_text)
    print(f"edited {TARGET.name}: context_manifest tool now omits folded turns (1 anchor)")
    print(f"{OK} APPLIED")

if __name__ == "__main__":
    main()
