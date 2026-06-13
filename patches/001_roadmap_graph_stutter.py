#!/usr/bin/env python3
"""001 - roadmap: log the graph-panel resize-stutter fix under Phase 1 (FIX-ASAP)."""
import sys, pathlib, shutil

ROOT   = pathlib.Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs" / "ROADMAP_V1.md"
BAKDIR = ROOT / "docs" / ".bak"
BAK    = BAKDIR / "ROADMAP_V1.md.pre001.bak"

ANCHOR = "### Phase 1 - Stabilize / refactor / tests / cleanup\n"
INSERT = (
    "- **[FIX-ASAP] Graph panel resize stutter (frontend)** - the metrics graph(s)\n"
    "  fully redraw on every resize/scale movement. Decouple resize from data\n"
    "  redraw: throttle resize via ResizeObserver + requestAnimationFrame, memoize\n"
    "  the series (useMemo) so resizing never recomputes data, and prefer committing\n"
    "  the redraw on resize-END rather than per-frame. Confirm the charting lib first.\n"
    "  (User req 2026-06-13.)\n"
)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"
    if mode == "--revert":
        if BAK.exists():
            shutil.copy2(BAK, TARGET); print("\u21a9\ufe0f REVERTED docs/ROADMAP_V1.md from .bak")
        else:
            print("\u274c ABORT (nothing written): no .bak found")
        return
    if not TARGET.exists():
        print(f"\u274c ABORT (nothing written): {TARGET} not found"); return
    text = TARGET.read_text(encoding="utf-8")
    n = text.count(ANCHOR)
    if n != 1:
        print(f"\u274c ABORT (nothing written): anchor count {n} != 1"); return
    if INSERT in text:
        print("\u274c ABORT (nothing written): already applied"); return
    new = text.replace(ANCHOR, ANCHOR + INSERT, 1)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK (anchor x1, insert 6 lines)"); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK)
    TARGET.write_text(new, encoding="utf-8")
    print("\u2705 APPLIED docs/ROADMAP_V1.md (+6 lines; .bak at docs/.bak/)")

if __name__ == "__main__":
    main()
