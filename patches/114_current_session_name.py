#!/usr/bin/env python3
"""114: surface the active session name (manager.current_session_name) in GET /session for the header."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MGR = ROOT / "apps" / "rldeck" / "api" / "services" / "autopilot_manager.py"
RTR = ROOT / "apps" / "rldeck" / "api" / "routers" / "autopilot.py"
BAKDIR = ROOT / "docs" / ".bak"

MGR_OLD = "    def save_current_session_as(self, name: str) -> str:"
MGR_NEW = ('    def current_session_name(self) -> str:\n'
           '        """The active session id/name (Option-1: name == session_id)."""\n'
           '        return self._session_id\n\n'
           '    def save_current_session_as(self, name: str) -> str:')

RTR_OLD = '''@router.get("/session")
async def list_sessions():
    return {"sessions": [{"name": s, "modified": ""} for s in get_manager().list_store_sessions()]}'''
RTR_NEW = '''@router.get("/session")
async def list_sessions():
    mgr = get_manager()
    return {"sessions": [{"name": s, "modified": ""} for s in mgr.list_store_sessions()],
            "current": mgr.current_session_name()}'''

PLAN = [
    (MGR, [(MGR_OLD, MGR_NEW)], "autopilot_manager.py.pre114.bak"),
    (RTR, [(RTR_OLD, RTR_NEW)], "autopilot.py.pre114.bak"),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        ok = True
        for tgt, _, bname in PLAN:
            bak = BAKDIR / bname
            if bak.exists(): tgt.write_text(bak.read_text(encoding="utf-8"), encoding="utf-8")
            else: ok = False; print("\u274c missing .bak %s" % bak)
        if ok: print("\u2705 REVERTED manager + router")
        return
    staged = []
    for tgt, edits, bname in PLAN:
        src = tgt.read_text(encoding="utf-8"); out = src
        for i, (old, new) in enumerate(edits, 1):
            n = out.count(old)
            if n != 1:
                print("\u274c ABORT (nothing written): %s edit %d count=%d (expected 1)" % (tgt.name, i, n)); return
            out = out.replace(old, new, 1)
        try:
            ast.parse(out)
        except SyntaxError as e:
            print("\u274c ABORT (nothing written): %s ast.parse failed: %s" % (tgt.name, e)); return
        staged.append((tgt, src, out, bname))
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: manager 1/1 + router 1/1; ast clean; /session now returns current name"); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    for tgt, src, out, bname in staged:
        (BAKDIR / bname).write_text(src, encoding="utf-8")
        tgt.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED: current_session_name() + /session 'current' field | 2 .baks in docs/.bak/")

if __name__ == "__main__":
    main()
