#!/usr/bin/env python3
"""121: agent_name default in settings.py; manager injects 'Your name is X' onto the LLM system message (read from settings.json each turn)."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SET = ROOT / "apps" / "rldeck" / "api" / "routers" / "settings.py"
MGR = ROOT / "apps" / "rldeck" / "api" / "services" / "autopilot_manager.py"
RTR = ROOT / "apps" / "rldeck" / "api" / "routers" / "autopilot.py"
BAKDIR = ROOT / "docs" / ".bak"

SET_OLD = '    "user_id": "user1",'
SET_NEW = '    "user_id": "user1",\n    "agent_name": "Alice",'

MGR_OLD = '''    def get_system_prompt(self) -> str:
        return self._system_prompt'''
MGR_NEW = '''    def get_system_prompt(self) -> str:
        return self._system_prompt

    def _agent_name(self) -> str:
        try:
            cfg = json.loads(Path("data/user_config/settings.json").read_text(encoding="utf-8"))
            return (cfg.get("agent_name") or "Alice").strip() or "Alice"
        except Exception:
            return "Alice"

    def system_prompt_for_llm(self) -> str:
        # Name read fresh each turn so a UI change applies next message (no prompt-file edit).
        return f"Your name is {self._agent_name()}. You are the user's autopilot, guiding the user through reinforcement learning training.\\n\\n" + self._system_prompt'''

RTR_OLD = '            {"role": "system", "content": manager.get_system_prompt()},'
RTR_NEW = '            {"role": "system", "content": manager.system_prompt_for_llm()},'

PLAN = [
    (SET, [(SET_OLD, SET_NEW)], "settings.py.pre121.bak"),
    (MGR, [(MGR_OLD, MGR_NEW)], "autopilot_manager.py.pre121.bak"),
    (RTR, [(RTR_OLD, RTR_NEW)], "autopilot.py.pre121.bak"),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        ok = True
        for tgt, _, bname in PLAN:
            bak = BAKDIR / bname
            if bak.exists(): tgt.write_text(bak.read_text(encoding="utf-8"), encoding="utf-8")
            else: ok = False; print("\u274c missing .bak %s" % bak)
        if ok: print("\u2705 REVERTED settings.py + manager + router")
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
        print("\U0001f50d DRY RUN OK: settings+manager+router 1/1 each; ast clean; agent_name injected into LLM system msg"); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    for tgt, src, out, bname in staged:
        (BAKDIR / bname).write_text(src, encoding="utf-8")
        tgt.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED: agent_name default + system_prompt_for_llm() + router uses it | 3 .baks in docs/.bak/")

if __name__ == "__main__":
    main()
