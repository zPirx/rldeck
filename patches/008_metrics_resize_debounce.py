#!/usr/bin/env python3
"""008: debounce recharts ResponsiveContainer so resize commits one redraw on settle, not per-frame (gotcha: two identical tags - expect count 2)."""
import sys
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend/src/components/workshop/MetricsPanel.tsx"
BAKDIR = ROOT / "docs/.bak"
BAK    = BAKDIR / "MetricsPanel.tsx.pre008.bak"

OLD    = '<ResponsiveContainer width="100%" height="100%">'
NEW    = '<ResponsiveContainer width="100%" height="100%" debounce={100}>'
EXPECT = 2
OK     = "\u2713"  # verdict glyph (s1.2)

def abort(msg):
    print("ABORT (nothing written): " + msg)
    sys.exit(1)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"

    if mode == "--revert":
        if not BAK.exists():
            abort("no .bak to revert: " + str(BAK))
        TARGET.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print(OK + " REVERTED " + str(TARGET.relative_to(ROOT)) + " from " + BAK.name)
        return

    if not TARGET.exists():
        abort("target missing: " + str(TARGET))
    text = TARGET.read_text(encoding="utf-8")

    if NEW in text:
        abort("already applied (debounce present) - idempotent stop")
    n = text.count(OLD)
    if n != EXPECT:
        abort("anchor count " + str(n) + " != " + str(EXPECT) + " (cat -A the ResponsiveContainer tags)")

    new_text = text.replace(OLD, NEW)

    if mode == "--dry-run":
        print(OK + " DRY RUN OK: would add debounce={100} to " + str(EXPECT) + " ResponsiveContainer tags in " + str(TARGET.relative_to(ROOT)))
        return

    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(text, encoding="utf-8")
    TARGET.write_text(new_text, encoding="utf-8")
    print(OK + " APPLIED: debounce={100} on " + str(EXPECT) + " ResponsiveContainer tags in " + str(TARGET.relative_to(ROOT)) + " (.bak -> " + str(BAK.relative_to(ROOT)) + ")")

if __name__ == "__main__":
    main()
