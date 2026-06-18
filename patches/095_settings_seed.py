#!/usr/bin/env python3
"""patch 095: seed autopilot inference/ui/clipboard groups into settings.py DEFAULT_SETTINGS (additive; frontend repoint = patch 096)."""
import sys, ast, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "apps/rldeck/api/routers/settings.py"
BAK_DIR = ROOT / "docs/.bak"
BAK = BAK_DIR / "settings.py.pre095.bak"

ANCHOR = "    # Sound / notification system"
MARKER = '"autopilot_inference"'

NEW_BLOCK = '''    # Autopilot inference (sampling; panel-local)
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

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"

    if mode == "--revert":
        if not BAK.exists():
            print("❌ ABORT (nothing written): no backup at %s" % BAK)
            return
        shutil.copy2(BAK, TARGET)
        print("✅ REVERTED settings.py from %s" % BAK.name)
        return

    src = TARGET.read_text(encoding="utf-8")

    if MARKER in src:
        print("❌ ABORT (nothing written): autopilot_inference already present (already applied)")
        return

    n = src.count(ANCHOR)
    if n != 1:
        print("❌ ABORT (nothing written): anchor matched %d times, expected 1: %r" % (n, ANCHOR))
        return

    new_src = src.replace(ANCHOR, NEW_BLOCK + ANCHOR, 1)

    try:
        ast.parse(new_src)
    except SyntaxError as e:
        print("❌ ABORT (nothing written): result fails ast.parse: %s" % e)
        return

    added = new_src.count("\n") - src.count("\n")

    if mode == "--dry-run":
        print("🔍 anchor 1x | +%d lines | 3 groups (autopilot_inference/ui/clipboard) | ast.parse OK" % added)
        print("🔍 ✅ DRY RUN OK")
        return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK)
    TARGET.write_text(new_src, encoding="utf-8")
    print("✅ APPLIED settings.py: +%d lines, 3 groups seeded; .bak -> %s" % (added, BAK.name))

if __name__ == "__main__":
    main()
