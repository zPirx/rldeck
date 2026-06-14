#!/usr/bin/env python3
"""Patch 026: autopilot always-on - default enabled=true, remove the header toggle switch."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TGT  = ROOT/"frontend/src/components/workshop/AutopilotPanel.tsx"
BAK  = ROOT/"docs/.bak/AutopilotPanel.tsx.pre026.bak"
CHK="\u2713"; DRY="--dry-run" in sys.argv; REV="--revert" in sys.argv
def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)
if REV:
    if not BAK.exists(): abort("no .bak at %s" % BAK)
    TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
    print("REVERTED - AutopilotPanel.tsx from %s" % BAK.name); sys.exit(0)
src = TGT.read_text(encoding="utf-8")
EDITS = [
    ("  const [enabled,       setEnabled]       = useState(false);\n",
     "  const [enabled,       setEnabled]       = useState(true);  // patch026: always-on\n"),
    ("          {/* Enable/disable toggle */}\n"
     "          <button\n"
     "            className={cn(\"toggle-switch\", enabled && \"toggle-switch--on\")}\n"
     "            style={{ transform: \"scale(0.8)\", transformOrigin: \"center\" }}\n"
     "            onClick={handleToggleEnabled}\n"
     "            title={enabled ? \"Disable autopilot\" : \"Enable autopilot\"}\n"
     "          >\n"
     "            <span className=\"toggle-knob\" />\n"
     "          </button>\n",
     ""),
]
for old, new in EDITS:
    n = src.count(old)
    if n != 1: abort("anchor x%d (want 1) - maybe already applied: %r" % (n, old[:46]))
    src = src.replace(old, new, 1)
if DRY:
    print("would set enabled default=true + remove the toggle button")
    print(CHK + " DRY RUN OK"); sys.exit(0)
BAK.parent.mkdir(parents=True, exist_ok=True)
BAK.write_text(TGT.read_text(encoding="utf-8"), encoding="utf-8")
TGT.write_text(src, encoding="utf-8")
print("APPLIED - autopilot always-on; toggle removed (.bak -> %s)" % BAK.name)
