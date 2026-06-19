#!/usr/bin/env python3
"""107: remove the empty 'Behaviour' section header (+ orphan Auto-enable comment) above Guardrails."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "AutopilotPanel.tsx.pre107.bak"

OLD = (
    "        {/* \u2500\u2500 Auto-enable \u2500\u2500 */}\n"
    "        <div style={{ padding: \"8px 8px 4px\", fontSize: 9, color: \"var(--text3)\", textTransform: \"uppercase\",\n"
    "            letterSpacing: \"0.07em\", borderTop: \"1px solid var(--border)\", marginTop: 6 }}>\n"
    "          Behaviour\n"
    "        </div>\n"
)
NEW = ""

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED AutopilotPanel.tsx from %s" % BAK.name); return

    src = TGT.read_text(encoding="utf-8")
    n = src.count(OLD)
    if n != 1:
        print("\u274c ABORT (nothing written): anchor count=%d (expected 1) -- cat -A 682,686 to check the dash bytes" % n); return
    out = src.replace(OLD, NEW, 1)
    delta = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 1 anchor x1; Behaviour header removed (%d lines)" % delta); return

    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED AutopilotPanel.tsx: Behaviour header removed | .bak docs/.bak/%s | net %+d lines" % (BAK.name, delta))

if __name__ == "__main__":
    main()
