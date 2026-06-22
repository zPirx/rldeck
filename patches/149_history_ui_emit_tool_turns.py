#!/usr/bin/env python3
"""149: history_ui carries assistant tool_calls + tool_result pairing (tool_call_id/is_error) so it can become the sole chat source (frontend rebuild = later patch). Backend additive, inert until consumed."""
import sys, ast
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TGT = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
BAK = ROOT / "docs/.bak" / "store_compaction.py.pre149.bak"

# widen the turn SELECT to also fetch thinking + tool_calls_json
SEL_OLD = ('            "SELECT t.event_id, t.role, t.content, COALESCE(t.in_context,1), "\n'
           '            "       COALESCE(t.pinned,0), e.seq, t.evict_stub "')
SEL_NEW = ('            "SELECT t.event_id, t.role, t.content, COALESCE(t.in_context,1), "\n'
           '            "       COALESCE(t.pinned,0), e.seq, t.evict_stub, "\n'
           '            "       t.thinking, t.tool_calls_json "')

# widen the row unpack
UNP_OLD = '        for (tid, role, content, in_ctx, pinned, seq, stub) in rows:'
UNP_NEW = '        for (tid, role, content, in_ctx, pinned, seq, stub, thinking, tcj) in rows:'

# the post-148 turn-append block (anchor = the enriched dict)
APP_OLD = '''            _state = "folded" if in_ctx == 0 else ("evicted" if in_ctx == 2 else "live")
            _prev = (content or "")[:80]
            out.append({"seq": float(seq), "kind": "turn",
                        "role": role, "content": content or "",
                        "event_id": tid, "pinned": bool(pinned),
                        "in_context": in_ctx, "state": _state,
                        "preview": _prev})'''

APP_NEW = '''            _state = "folded" if in_ctx == 0 else ("evicted" if in_ctx == 2 else "live")
            _prev = (content or "")[:80]
            _entry = {"seq": float(seq), "kind": "turn",
                      "role": role, "content": content or "",
                      "event_id": tid, "pinned": bool(pinned),
                      "in_context": in_ctx, "state": _state,
                      "preview": _prev, "thinking": thinking or ""}
            if role == "assistant":
                _calls = []
                try:
                    import json as _j
                    for _d in (_j.loads(tcj or "[]") or []):
                        _calls.append({"id": _d.get("id", ""), "name": _d.get("name", ""),
                                       "args": _d.get("args", {}) or {}})
                except Exception:
                    _calls = []
                _entry["tool_calls"] = _calls
            elif role == "tool_result":
                try:
                    import json as _j
                    _p = _j.loads(tcj or "{}") or {}
                except Exception:
                    _p = {}
                _entry["tool_call_id"] = _p.get("tool_call_id", "")
                _entry["is_error"] = bool(_p.get("is_error", False))
            out.append(_entry)'''

def main():
    if REV:
        if not BAK.exists():
            print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return

    src = TGT.read_text()
    for label, old in (("SELECT", SEL_OLD), ("unpack", UNP_OLD), ("append", APP_OLD)):
        n = src.count(old)
        if n != 1:
            print(f"ABORT (nothing written): {label} anchor matched {n}x (want 1)"); return
    out = src.replace(SEL_OLD, SEL_NEW).replace(UNP_OLD, UNP_NEW).replace(APP_OLD, APP_NEW)
    try:
        ast.parse(out)
    except SyntaxError as e:
        print(f"ABORT (nothing written): ast.parse failed: {e}"); return

    if DRY:
        print("DRY RUN OK (check): 3 anchors 1x each, ast.parse clean; tool turns gain tool_calls / tool_call_id+is_error")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TGT.write_text(out)
    print(f"APPLIED (check): {TGT.name} history_ui emits tool turns (.bak written)")

main()
