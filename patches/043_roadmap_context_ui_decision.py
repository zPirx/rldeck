#!/usr/bin/env python3
"""patch043: settle the Context Management / Skills panel architecture in ROADMAP s2 (do-not-revisit)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs/ROADMAP_V2.md"
BAK = ROOT / "docs/.bak/ROADMAP_V2.md.pre043.bak"

ANCHOR = "- **TUI is frozen.**"
NEW = ("- **Context Management = ONE merged Workshop panel** (not dev-center's split Inspector + "
       "Files): background/compact by default (token gauge + evicted/dup counts), expandable to the "
       "full manifest (state/dedup/pin + evict/restore) for transparency. Reuse the ported manifest "
       "backend; fresh lean React UI beside Preset Studio.\n"
       "- **Agent skills panel is separate from rules.** A dedicated Workshop panel (label TBD: "
       "\"Skills\") surfaces the Phase-4 tool/skill store; RULE_REGISTRY / rule-management is a "
       "different axis (Phase 7 research engine), never folded into it.\n")

def main(argv):
    mode = argv[1] if len(argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            TARGET.write_text(BAK.read_text()); print("\u2705 REVERTED from %s" % BAK.name)
        else:
            print("\u274c ABORT (nothing written): no .bak")
        return
    src = TARGET.read_text()
    if "Context Management = ONE merged" in src:
        print("\u274c ABORT (nothing written): decision already present - idempotent stop"); return
    n = src.count(ANCHOR)
    if n != 1:
        print("\u274c ABORT (nothing written): anchor found %d times (want 1)" % n); return
    out = src.replace(ANCHOR, NEW + ANCHOR, 1)
    if mode == "--dry-run":
        print("\U0001f50d anchor matched x1; +%d lines" % (out.count("\n") - src.count("\n")))
        print("\u2705 DRY RUN OK"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); TARGET.write_text(out)
    print("\u2705 APPLIED: 2 settled-decision lines into ROADMAP s2; .bak -> %s" % BAK.name)

main(sys.argv)
