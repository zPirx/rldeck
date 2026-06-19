#!/usr/bin/env python3
"""119: session-name header element auto-widths (button fits name; input grows by char count)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "AutopilotPanel.tsx.pre119.bak"

E1_OLD = '              style={{ fontSize: 11, maxWidth: 160 }}'
E1_NEW = '              style={{ fontSize: 11, width: Math.max(8, renameVal.length + 1) + "ch" }}'

E2_OLD = '''              <button className="ap-session-btn" style={{ maxWidth: 160, padding: "0 4px" }}
                onClick={() => { setRenameVal(curSession); setRenaming(true); }}>
                <span style={{ fontSize: 11, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{curSession}</span>'''
E2_NEW = '''              <button className="ap-session-btn" style={{ padding: "0 4px" }}
                onClick={() => { setRenameVal(curSession); setRenaming(true); }}>
                <span style={{ fontSize: 11, whiteSpace: "nowrap" }}>{curSession}</span>'''

EDITS = [(E1_OLD, E1_NEW), (E2_OLD, E2_NEW)]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED AutopilotPanel.tsx from %s" % BAK.name); return
    src = TGT.read_text(encoding="utf-8")
    out = src
    for i, (old, new) in enumerate(EDITS, 1):
        n = out.count(old)
        if n != 1:
            print("\u274c ABORT (nothing written): edit %d anchor count=%d (expected 1)" % (i, n)); return
        out = out.replace(old, new, 1)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 2/2 anchors x1; name field auto-widths. TS via Vite."); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED AutopilotPanel.tsx: session-name auto-width | .bak docs/.bak/%s" % BAK.name)

if __name__ == "__main__":
    main()
