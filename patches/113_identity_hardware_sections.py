#!/usr/bin/env python3
"""113: split Settings 'Application & Hardware' into Identity (User ID) + Hardware; align SECTIONS nav."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "SettingsTab.tsx"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "SettingsTab.tsx.pre113.bak"

A_OLD = '  { id: "app",      label: "Application",'
A_NEW = '  { id: "identity", label: "Identity",    icon: "\U0001f464" },\n  { id: "app",      label: "Hardware",'

B1_OLD = '          <Sep id="app" title="Application & Hardware" />'
B1_NEW = '          <Sep id="identity" title="Identity" />'

B2_OLD = '''              placeholder="user1"
            />
          </Row>


          <Row label="Enable GPU Training" hint="Attempt to bind TensorFlow to CUDA devices if available" search={q}>'''
B2_NEW = '''              placeholder="user1"
            />
          </Row>


          <Sep id="app" title="Hardware" />
          <Row label="Enable GPU Training" hint="Attempt to bind TensorFlow to CUDA devices if available" search={q}>'''

EDITS = [(A_OLD, A_NEW), (B1_OLD, B1_NEW), (B2_OLD, B2_NEW)]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED SettingsTab.tsx from %s" % BAK.name); return
    src = TGT.read_text(encoding="utf-8")
    out = src
    for i, (old, new) in enumerate(EDITS, 1):
        n = out.count(old)
        if n != 1:
            print("\u274c ABORT (nothing written): edit %d anchor count=%d (expected 1)" % (i, n)); return
        out = out.replace(old, new, 1)
    delta = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 3/3 anchors x1; Identity + Hardware split (+%d lines). TS via Vite." % delta); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED SettingsTab.tsx: Identity/Hardware sections | .bak docs/.bak/%s | net %+d lines" % (BAK.name, delta))

if __name__ == "__main__":
    main()
