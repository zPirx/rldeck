#!/usr/bin/env python3
"""patch046: repoint AGENT_PIPELINE_REF skill citations from the removed 190..208 patch files to store_skills.py + tool_registry.py."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs/AGENT_PIPELINE_REF.md"
BAK = ROOT / "docs/.bak/AGENT_PIPELINE_REF.md.pre046.bak"
SENTINEL = "tool_registry.py UseSkill/EndSkill"

EDITS = [
    ("| skill spans | store_skills.py (220L) + patches 190..208 | OWED (patch 6) |",
     "| skill spans | store_skills.py (220L) + tool_registry.py (UseSkill/EndSkill) | OWED (patch 6) |",
     "status-map skill row"),
    ("## 3. SKILL SYSTEM (store_skills.py + patches 190..208)",
     "## 3. SKILL SYSTEM (store_skills.py + tool_registry.py UseSkill/EndSkill)",
     "s3 header"),
    ("built in patch `194a`",
     "built by store_skills.record_skill_start",
     "s3 194a citation"),
    ("Qt SkillSpanPanel (194b)",
     "Qt SkillSpanPanel (dev-center, removed)",
     "s3 194b citation"),
]

def main(argv):
    mode = argv[1] if len(argv) > 1 else "--apply"
    if not TARGET.exists():
        print("\u274c ABORT (nothing written): %s missing" % TARGET.relative_to(ROOT)); return
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text()); print("\u2705 REVERTED from %s" % BAK.name)
        else:
            print("\u274c ABORT (nothing written): no .bak")
        return
    src = TARGET.read_text()
    if SENTINEL in src:
        print("\u274c ABORT (nothing written): citation already fixed - idempotent stop"); return
    for anchor, _, label in EDITS:
        n = src.count(anchor)
        if n != 1:
            print("\u274c ABORT (nothing written): anchor [%s] found %d times (want 1)" % (label, n)); return
    out = src
    for anchor, repl, _ in EDITS:
        out = out.replace(anchor, repl, 1)
    if mode == "--dry-run":
        print("\U0001f50d 4 anchors matched x1; no dead 190..208 file references remain")
        print("\u2705 DRY RUN OK"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); TARGET.write_text(out)
    print("\u2705 APPLIED: skill citations repointed to store_skills.py + tool_registry.py; .bak -> %s" % BAK.name)

main(sys.argv)
