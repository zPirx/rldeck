#!/usr/bin/env python3
"""012: checkout - retire FIX-ASAP (s8->s4 baseline) + log KPI-panel UX & dep debt (s9)."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
TARGET=ROOT/"docs/ROADMAP_V1.md"
BAKDIR=ROOT/"docs/.bak"; BAK=BAKDIR/"ROADMAP_V1.md.pre012.bak"
OK="\u2713"
EDITS=[
 ("- **[FIX-ASAP] Graph panel resize stutter (frontend)** - the metrics graph(s)\n"
  "  fully redraw on every resize/scale movement. Decouple resize from data\n"
  "  redraw: throttle resize via ResizeObserver + requestAnimationFrame, memoize\n"
  "  the series (useMemo) so resizing never recomputes data, and prefer committing\n"
  "  the redraw on resize-END rather than per-frame. Confirm the charting lib first.\n"
  "  (User req 2026-06-13.)\n",
  ""),
 ("  chat, inline tool frames, confirmation dialog, guardrail UI).",
  "  chat, inline tool frames, confirmation dialog, guardrail UI).\n"
  "- **Metrics charts on uPlot (canvas):** smooth live resize, hover tooltip, stable\n"
  "  full-res axes, Ep/pt binning; recharts dropped from MetricsPanel (008..012, 2026-06-14)."),
 ("  ~3.5k tok vs the ~1.2k estimate (21 TOOL_SCHEMAS + system prompt, invisible to the estimate).",
  "  ~3.5k tok vs the ~1.2k estimate (21 TOOL_SCHEMAS + system prompt, invisible to the estimate).\n"
  "- **[UX] Metrics KPI panel shows the last finished/interrupted run, not the gallery-\n"
  "  selected run** - intended but confusing (graph follows selection, KPIs do not). Rethink\n"
  "  the concept (user, 2026-06-14).\n"
  "- `uplot` dep added (frontend); `patches/011_uplot_spline.py` optional/not adopted (linear);\n"
  "  MetricsPanel .bak chain in docs/.bak/ - sweep when stable."),
]
def abort(m): print("ABORT (nothing written): "+m); sys.exit(1)
def main():
    mode=sys.argv[1] if len(sys.argv)>1 else "--apply"
    if mode=="--revert":
        if not BAK.exists(): abort("no .bak: "+str(BAK))
        TARGET.write_text(BAK.read_text(encoding="utf-8"),encoding="utf-8")
        print(OK+" REVERTED "+str(TARGET.relative_to(ROOT))+" from "+BAK.name); return
    if not TARGET.exists(): abort("target missing")
    text=TARGET.read_text(encoding="utf-8")
    if "Metrics charts on uPlot" in text: abort("already applied")
    new=text
    for old,repl in EDITS:
        n=new.count(old)
        if n!=1: abort("anchor count "+str(n)+" != 1 for: "+old[:46])
        new=new.replace(old,repl)
    if mode=="--dry-run":
        print(OK+" DRY RUN OK: 3 anchors (s8 retire, s4 baseline, s9 debt) in "+str(TARGET.relative_to(ROOT))); return
    BAKDIR.mkdir(parents=True,exist_ok=True); BAK.write_text(text,encoding="utf-8"); TARGET.write_text(new,encoding="utf-8")
    print(OK+" APPLIED: FIX-ASAP -> s4 baseline; s9 debt added in "+str(TARGET.relative_to(ROOT))+" (.bak -> "+str(BAK.relative_to(ROOT))+")")
if __name__=="__main__": main()
