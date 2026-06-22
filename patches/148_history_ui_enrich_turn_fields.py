#!/usr/bin/env python3
"""148: history_ui turn dicts emit event_id/pinned/in_context/state/preview (already in the SELECT) - kebab prerequisite, additive."""
import sys, ast
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TGT = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
BAK = ROOT / "docs/.bak" / "store_compaction.py.pre148.bak"

OLD = '''            out.append({"seq": float(seq), "kind": "turn",
                        "role": role, "content": content or ""})'''

NEW = '''            _state = "folded" if in_ctx == 0 else ("evicted" if in_ctx == 2 else "live")
            _prev = (content or "")[:80]
            out.append({"seq": float(seq), "kind": "turn",
                        "role": role, "content": content or "",
                        "event_id": tid, "pinned": bool(pinned),
                        "in_context": in_ctx, "state": _state,
                        "preview": _prev})'''

def main():
    if REV:
        if not BAK.exists():
            print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return

    src = TGT.read_text()
    n = src.count(OLD)
    if n != 1:
        print(f"ABORT (nothing written): turn-append anchor matched {n}x (want 1)"); return
    out = src.replace(OLD, NEW)
    try:
        ast.parse(out)
    except SyntaxError as e:
        print(f"ABORT (nothing written): ast.parse failed: {e}"); return

    if DRY:
        print("DRY RUN OK (check): anchor 1x, ast.parse clean; turn dicts gain event_id/pinned/in_context/state/preview")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TGT.write_text(out)
    print(f"APPLIED (check): {TGT.name} turn emission enriched (+5 fields, .bak written)")

main()
