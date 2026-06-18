#!/usr/bin/env python3
"""093: reload chat history on autopilot-activity (gated !streaming) + at SSE turn-end -> clears stale [evicted]."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
F = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"

E1_OLD = "  useEffect(() => { reloadHistory(); }, [reloadHistory]);"
E1_NEW = '''  useEffect(() => { reloadHistory(); }, [reloadHistory]);
  useEffect(() => {
    const onActivity = () => { if (!streaming) reloadHistory(); };
    window.addEventListener("autopilot-activity", onActivity);
    return () => window.removeEventListener("autopilot-activity", onActivity);
  }, [reloadHistory, streaming]);'''

E2_OLD = '      case "done": {'
E2_NEW = '''      case "done": {
        setTimeout(() => reloadHistory(), 0);  // 093: resync chat with spine (evict/restore/pin/compaction)'''

EDITS = [(E1_OLD, E1_NEW, 1), (E2_OLD, E2_NEW, 1)]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    b = BAK / (F.name + ".pre093.bak")
    if mode == "--revert":
        if b.exists():
            shutil.copy2(b, F); print("\u2705 REVERTED: AutopilotPanel.tsx from docs/.bak/")
        return
    src = F.read_text()
    for old, _, cnt in EDITS:
        if src.count(old) != cnt:
            print(f"\u274c ABORT (nothing written): matched {src.count(old)}x (expected {cnt}): {old[:46]!r}")
            sys.exit(1)
    out = src
    for old, new, _ in EDITS:
        out = out.replace(old, new, 1)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 2 anchors matched (1 each) [TS validated by Vite on save]")
        return
    BAK.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, b)
    F.write_text(out)
    print("\u2705 APPLIED: AutopilotPanel.tsx <- reload on activity + turn-end (2 anchors, .bak saved)")

main()
