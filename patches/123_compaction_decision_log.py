#!/usr/bin/env python3
"""123: log the compaction decision (current/threshold/exact/force) to diagnose why a fold does/doesn't fire."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "apps" / "rldeck" / "api" / "services" / "autopilot_manager.py"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "autopilot_manager.py.pre123.bak"

OLD = '''        current = getattr(self, "_last_prompt_tokens", 0) or sum(
            estimate_tokens(m) for m in msgs)
        if not force and current <= threshold:
            return False'''
NEW = '''        current = getattr(self, "_last_prompt_tokens", 0) or sum(
            estimate_tokens(m) for m in msgs)
        logger.info("[autopilot] compaction check: current=%d threshold=%d exact=%d est=%d force=%s msgs=%d",
                    current, threshold, getattr(self, "_last_prompt_tokens", 0),
                    sum(estimate_tokens(m) for m in msgs), force, len(msgs))
        if not force and current <= threshold:
            return False'''

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED autopilot_manager.py from %s" % BAK.name); return
    src = TGT.read_text(encoding="utf-8")
    n = src.count(OLD)
    if n != 1:
        print("\u274c ABORT (nothing written): anchor count=%d (expected 1)" % n); return
    out = src.replace(OLD, NEW, 1)
    try:
        ast.parse(out)
    except SyntaxError as e:
        print("\u274c ABORT (nothing written): ast.parse failed: %s" % e); return
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 1 anchor x1; ast clean; compaction-decision log added"); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED autopilot_manager.py: compaction-decision log | .bak docs/.bak/%s" % BAK.name)

if __name__ == "__main__":
    main()
