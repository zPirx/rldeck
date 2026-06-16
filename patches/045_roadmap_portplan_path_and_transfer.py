#!/usr/bin/env python3
"""patch045: repath port plan to docs/, clear the MISSING debt, point at the frozen dev-center transfer, pin the docs-location rule."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs/ROADMAP_V2.md"
BAK = ROOT / "docs/.bak/ROADMAP_V2.md.pre045.bak"

SENTINEL = "Session-start docs live under"

EDITS = [
    ("(the deep model) - docs/dev_center_ref/AUTOPILOT_PORT_PLAN.md",
     "(the deep model) - docs/AUTOPILOT_PORT_PLAN.md",
     "header path"),
    ("`docs/dev_center_ref/` (incl. `AUTOPILOT_PORT_PLAN.md`) are reference seeds.",
     "`docs/dev_center_ref/` (frozen dev-center code/) + `docs/AGENT_PIPELINE_REF.md` (the port map) are reference seeds; the port plan is `docs/AUTOPILOT_PORT_PLAN.md`.",
     "s3 reference-seeds + AGENT_PIPELINE_REF pointer"),
    ("(`AUTOPILOT_PORT_PLAN.md` is referenced but MISSING on disk - s9.)",
     "(`AUTOPILOT_PORT_PLAN.md` lives at docs/ - recreated 2026-06-16.)",
     "Phase 2 inline MISSING note"),
    ("- `docs/dev_center_ref/AUTOPILOT_PORT_PLAN.md` is MISSING on disk yet referenced by\n  the header + s8 (Phases 2/4/5/6) - recreate it or drop the references.",
     "- [RESOLVED 2026-06-16] `docs/AUTOPILOT_PORT_PLAN.md` recreated on disk (no longer\n  missing); frozen dev-center source in `docs/dev_center_ref/code/` + map in `docs/AGENT_PIPELINE_REF.md`.",
     "s9 MISSING debt (2-line bullet)"),
    ("- **TUI is frozen.**",
     "- **Session-start docs live under `docs/`.** Every file the next session opens at "
     "startup - port plan, `AGENT_PIPELINE_REF.md`, the dependency census, concepts, the "
     "baton - stays directly in `docs/` (frozen code under `docs/dev_center_ref/`); a "
     "misfiled doc (the port plan) cost a re-paste.\n- **TUI is frozen.**",
     "s2 docs-location rule (insert before TUI)"),
]

def main(argv):
    mode = argv[1] if len(argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text()); print("\u2705 REVERTED from %s" % BAK.name)
        else:
            print("\u274c ABORT (nothing written): no .bak")
        return
    src = TARGET.read_text()
    if SENTINEL in src:
        print("\u274c ABORT (nothing written): transfer edits already present - idempotent stop"); return
    for anchor, _, label in EDITS:
        n = src.count(anchor)
        if n != 1:
            print("\u274c ABORT (nothing written): anchor [%s] found %d times (want 1)" % (label, n)); return
    out = src
    for anchor, repl, _ in EDITS:
        out = out.replace(anchor, repl, 1)
    if mode == "--dry-run":
        print("\U0001f50d 5 anchors matched x1; net %+d lines" % (out.count("\n") - src.count("\n")))
        print("\u2705 DRY RUN OK"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); TARGET.write_text(out)
    print("\u2705 APPLIED: repath + MISSING cleared + transfer pointer + docs-location rule; .bak -> %s" % BAK.name)

main(sys.argv)
