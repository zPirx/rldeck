#!/usr/bin/env python3
"""011: uPlot lines use spline interpolation (match recharts' old monotone look) - visual only, no data dropped (gotcha: splines can overshoot below floored/epsilon axes)."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
TARGET=ROOT/"frontend/src/components/workshop/MetricsPanel.tsx"
BAKDIR=ROOT/"docs/.bak"
BAK=BAKDIR/"MetricsPanel.tsx.pre011.bak"
OK="\u2713"
OLD="        ...series.map(s => ({ label: s.label, stroke: s.color, width: 1.5, points: { show: false } })),"
NEW="        ...series.map(s => ({ label: s.label, stroke: s.color, width: 1.5, points: { show: false }, paths: uPlot.paths.spline() })),"
def abort(m): print("ABORT (nothing written): "+m); sys.exit(1)
def main():
    mode=sys.argv[1] if len(sys.argv)>1 else "--apply"
    if mode=="--revert":
        if not BAK.exists(): abort("no .bak: "+str(BAK))
        TARGET.write_text(BAK.read_text(encoding="utf-8"),encoding="utf-8")
        print(OK+" REVERTED "+str(TARGET.relative_to(ROOT))+" from "+BAK.name); return
    if not TARGET.exists(): abort("target missing: "+str(TARGET))
    text=TARGET.read_text(encoding="utf-8")
    if "uPlot.paths.spline()" in text: abort("already applied (spline present)")
    n=text.count(OLD)
    if n!=1: abort("anchor count "+str(n)+" != 1 (cat -A the series.map line)")
    new=text.replace(OLD,NEW)
    if mode=="--dry-run":
        print(OK+" DRY RUN OK: spline on the shared series builder in "+str(TARGET.relative_to(ROOT))); return
    BAKDIR.mkdir(parents=True,exist_ok=True)
    BAK.write_text(text,encoding="utf-8")
    TARGET.write_text(new,encoding="utf-8")
    print(OK+" APPLIED: spline interpolation in "+str(TARGET.relative_to(ROOT))+" (.bak -> "+str(BAK.relative_to(ROOT))+")")
if __name__=="__main__": main()
