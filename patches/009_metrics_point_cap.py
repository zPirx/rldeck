#!/usr/bin/env python3
"""009: cap rendered points (~1000, auto-interval) + memoize data/normData - kills the redraw firehose (gotcha: averaging smooths single-episode spikes)."""
import sys
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend/src/components/workshop/MetricsPanel.tsx"
BAKDIR = ROOT / "docs/.bak"
BAK    = BAKDIR / "MetricsPanel.tsx.pre009.bak"
OK     = "\u2713"

EDITS = [
    ("const INTERVAL_OPTIONS = [1, 10, 25, 50, 100, 200, 500];",
     "const INTERVAL_OPTIONS = [1, 10, 25, 50, 100, 200, 500];\nconst MAX_POINTS = 1000;  // hard cap on rendered points (redraw cost ~ point count)"),
    ("  const data = downsample(displayData, intervalSize);",
     "  const data = useMemo(() => {\n    const auto = Math.max(intervalSize, Math.ceil(displayData.length / MAX_POINTS));\n    return downsample(displayData, auto);\n  }, [displayData, intervalSize]);"),
    ("  const { normalized: normData, ranges } = buildNormalized(data, visibleSeries.map(s => s.key));",
     "  const { normalized: normData, ranges } = useMemo(\n    () => buildNormalized(data, visibleSeries.map(s => s.key)),\n    [data, visible],\n  );"),
]

def abort(m):
    print("ABORT (nothing written): " + m); sys.exit(1)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists(): abort("no .bak: " + str(BAK))
        TARGET.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print(OK + " REVERTED " + str(TARGET.relative_to(ROOT)) + " from " + BAK.name); return
    if not TARGET.exists(): abort("target missing: " + str(TARGET))
    text = TARGET.read_text(encoding="utf-8")
    if "MAX_POINTS" in text: abort("already applied (MAX_POINTS present)")
    new = text
    for old, repl in EDITS:
        n = new.count(old)
        if n != 1: abort("anchor count " + str(n) + " != 1 for: " + old[:48])
        new = new.replace(old, repl)
    if mode == "--dry-run":
        print(OK + " DRY RUN OK: 3 anchors matched (cap + 2 memos) in " + str(TARGET.relative_to(ROOT))); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(text, encoding="utf-8")
    TARGET.write_text(new, encoding="utf-8")
    print(OK + " APPLIED: point cap + 2 memos in " + str(TARGET.relative_to(ROOT)) + " (.bak -> " + str(BAK.relative_to(ROOT)) + ")")

if __name__ == "__main__":
    main()
