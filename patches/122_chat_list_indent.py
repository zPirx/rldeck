#!/usr/bin/env python3
"""122: indent markdown lists inside chat bubbles so ol/ul markers sit within the bubble, not outside."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "index.css"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "index.css.pre122.bak"

OLD = '''.ap-msg-bubble--user {
  background: var(--surface3);
  color: var(--text); text-align: right;
}'''
NEW = '''.ap-msg-bubble--user {
  background: var(--surface3);
  color: var(--text); text-align: right;
}
.ap-msg-bubble ol, .ap-msg-bubble ul { padding-left: 1.4em; margin: 4px 0; }
.ap-msg-bubble li { margin: 1px 0; }'''

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED index.css from %s" % BAK.name); return
    src = TGT.read_text(encoding="utf-8")
    n = src.count(OLD)
    if n != 1:
        print("\u274c ABORT (nothing written): anchor count=%d (expected 1)" % n); return
    out = src.replace(OLD, NEW, 1)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 1 anchor x1; chat-bubble list indent added"); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED index.css: chat-bubble list indent | .bak docs/.bak/%s" % BAK.name)

if __name__ == "__main__":
    main()
