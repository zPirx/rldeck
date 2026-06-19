#!/usr/bin/env python3
"""108: remove inert duplicate groups (autopilot_inference/ui/clipboard) from settings.py DEFAULT_SETTINGS."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "apps" / "rldeck" / "api" / "routers" / "settings.py"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "settings.py.pre108.bak"

OLD = '''    # Autopilot inference (sampling; panel-local)
    "autopilot_inference": {
        "temperature": 0.6,
        "top_p": 0.95,
        "max_tokens": 4096,
        "enable_thinking": False,
        "thinking_budget": -1,
        "compact_threshold": 24000,
    },
    # Autopilot UI (panel-local one-time config)
    "autopilot_ui": {
        "chat_font_size": 12,
        "input_rows": 2,
        "serverlog_rows": 8,
        "serverlog_font": 9,
    },
    # Autopilot clipboard / export
    "autopilot_clipboard": {
        "include_tools": True,
        "include_thinking": True,
    },
'''
NEW = ''

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED settings.py from %s" % BAK.name); return

    src = TGT.read_text(encoding="utf-8")
    n = src.count(OLD)
    if n != 1:
        print("\u274c ABORT (nothing written): anchor count=%d (expected 1) -- cat -A 48,70" % n); return
    out = src.replace(OLD, NEW, 1)
    try:
        ast.parse(out)
    except SyntaxError as e:
        print("\u274c ABORT (nothing written): ast.parse failed: %s" % e); return
    delta = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 1 anchor x1; ast.parse clean; 3 dead groups removed (%d lines)" % delta); return

    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED settings.py: dropped inference/ui/clipboard defaults | .bak docs/.bak/%s | net %+d lines" % (BAK.name, delta))

if __name__ == "__main__":
    main()
