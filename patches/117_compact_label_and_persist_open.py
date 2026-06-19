#!/usr/bin/env python3
"""117: 'Compact at (tokens)' -> 'Compact at'; persist SettingsControls open-state + move hook above early return (fold-on-return + 083 hook-order fix)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "AutopilotPanel.tsx.pre117.bak"

E1_OLD = '{ label: "Compact at (tokens)", key: "compact_threshold"'
E1_NEW = '{ label: "Compact at", key: "compact_threshold"'

E2_OLD = '''  if (collapsed) return null;
  const [open, setOpen] = useState(false);'''
E2_NEW = '''  const [open, setOpen] = usePersistentState("rldeck_ap_settings_open", true);
  if (collapsed) return null;'''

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
        print("\U0001f50d DRY RUN OK: 2/2 anchors x1; label trimmed + settings-open persisted (hook moved above return). TS via Vite."); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED AutopilotPanel.tsx: Compact label + persistent settings-open | .bak docs/.bak/%s" % BAK.name)

if __name__ == "__main__":
    main()
