#!/usr/bin/env python3
"""Patch 027: (B) remove chat-bubble borders, keep backgrounds;
   (D) settings panel unfolds upward (column-reverse) so its header stays pinned at the bottom."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TGT  = ROOT/"frontend/src/index.css"
BAK  = ROOT/"docs/.bak/index.css.pre027.bak"
CHK="\u2713"; DRY="--dry-run" in sys.argv; REV="--revert" in sys.argv
def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)
if REV:
    if not BAK.exists(): abort("no .bak at %s" % BAK)
    TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
    print("REVERTED - index.css from %s" % BAK.name); sys.exit(0)
src = TGT.read_text(encoding="utf-8")
EDITS = [
    ("  border: 1px solid var(--border); white-space: pre-wrap; word-break: break-word;\n",
     "  white-space: pre-wrap; word-break: break-word;\n"),
    ("  background: var(--surface3); border-color: var(--border2);\n",
     "  background: var(--surface3);\n"),
    (".ap-inference-panel { border-top: 1px solid var(--border); background: var(--surface); flex-shrink: 0; }\n",
     ".ap-inference-panel { border-top: 1px solid var(--border); background: var(--surface); flex-shrink: 0; display: flex; flex-direction: column-reverse; }\n"),
]
for old, new in EDITS:
    n = src.count(old)
    if n != 1: abort("anchor x%d (want 1): %r" % (n, old.strip()[:48]))
    src = src.replace(old, new, 1)
if DRY:
    print("would: bubble borders off (base + --user) + column-reverse settings panel")
    print(CHK + " DRY RUN OK"); sys.exit(0)
BAK.parent.mkdir(parents=True, exist_ok=True)
BAK.write_text(TGT.read_text(encoding="utf-8"), encoding="utf-8")
TGT.write_text(src, encoding="utf-8")
print("APPLIED - index.css: bubble borders removed + settings unfolds upward")
