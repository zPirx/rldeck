#!/usr/bin/env python3
"""Checkout: READ_FIRST refs ROADMAP_V1.md -> ROADMAP_V2.md + add 2 s14 scars."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TGT  = ROOT/"docs/READ_FIRST_CLAUDE.md"
BAK  = ROOT/"docs/.bak/READ_FIRST_CLAUDE.md.preck2.bak"
CHK="\u2713"; DRY="--dry-run" in sys.argv; REV="--revert" in sys.argv
def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)
if REV:
    if not BAK.exists(): abort("no .bak at %s" % BAK)
    TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
    print("REVERTED - READ_FIRST from .bak"); sys.exit(0)
src = TGT.read_text(encoding="utf-8")
nrefs = src.count("ROADMAP_V1.md")
if nrefs == 0: abort("no ROADMAP_V1.md refs found - already swept?")
src = src.replace("ROADMAP_V1.md", "ROADMAP_V2.md")
scar_anchor = ("- A full file shipped as an artifact (\"save this file\") instead of a "
               "single-paste `cat > file << 'EOF'` heredoc made the handoff confusing - "
               "deliver rewrites as heredocs too (s1).\n")
scar_new = (scar_anchor +
            "- A UI bug that fails once means the assembled view LIED - read the actual "
            "render path + CSS before re-patching a frontend symptom (the 028 autoscroll "
            "misdiagnosis: blamed an animation that did not exist). Probe-first is not "
            "backend-only.\n"
            "- Track promised-but-undelivered items EXPLICITLY - a \"planned\" feature can "
            "silently never ship (the always-on toggle removal sat planned for several "
            "turns until called out).\n")
if src.count(scar_anchor) != 1: abort("s14 scar anchor x%d (want 1)" % src.count(scar_anchor))
src = src.replace(scar_anchor, scar_new, 1)
if DRY:
    print("would: %d ROADMAP_V1->V2 refs + 2 s14 scars" % nrefs)
    print(CHK + " DRY RUN OK"); sys.exit(0)
BAK.parent.mkdir(parents=True, exist_ok=True)
BAK.write_text(TGT.read_text(encoding="utf-8"), encoding="utf-8")
TGT.write_text(src, encoding="utf-8")
print("APPLIED - READ_FIRST: %d V1->V2 refs + 2 scars (.bak saved)" % nrefs)
