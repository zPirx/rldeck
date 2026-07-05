#!/usr/bin/env python3
"""198: session_start.sh - drop the LINT BASELINE phase (black/ruff full-tree,
the slowness) -> dedicated lint.sh; add craftwerk's SUMMARY block (OK/!!/??
counts, paste-only-failures)."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "session_start.sh"
BAK = ROOT / "docs/.bak/session_start.sh.pre198.bak"
DRY = "--dry-run" in sys.argv

OLD_LINT = """echo "=== LINT BASELINE (report only, NOT gated) ==="
if command -v ruff >/dev/null 2>&1; then echo "  ruff:  $(ruff check src apps 2>/dev/null | grep -m1 Found || echo clean)"
else echo "  ruff:  not installed in this env (pip install ruff)"; fi
if command -v black >/dev/null 2>&1; then echo "  black: $(black --check . 2>&1 | tail -1)"
else echo "  black: not installed"; fi
echo
"""
NEW_LINT = """# LINT moved to ./lint.sh (198) - full-tree black/ruff made every checkout slow.
"""

OLD_TAIL = """echo ">> Step-zero complete. Read the docs/FOLLOWUP_*.md baton for frontier + greps."
"""
NEW_TAIL = """echo ">> Step-zero complete. Read the docs/FOLLOWUP_*.md baton for frontier + greps."

echo ""
echo "############ SUMMARY ############"
sleep 0.3
NOK=$(grep -c "^  OK " "$S11LOG" || true)
NBAD=$(grep -c "^  !! " "$S11LOG" || true)
NMISS=$(grep -c "^  ?? " "$S11LOG" || true)
echo "  OK: $NOK   !!: $NBAD   ??: $NMISS"
if [ "$NBAD" -eq 0 ] && [ "$NMISS" -eq 0 ]; then
  echo "\\u2705 ALL GREEN - proceed with the baton frontier."
else
  echo "\\u274c ATTENTION - copy from here down and paste to the assistant:"
  grep -E "^  (!!|\\?\\?) " "$S11LOG"
fi
rm -f "$S11LOG"
"""

OLD_PH3 = """echo "############ PHASE 3 - VERIFY ############"
"""
NEW_PH3 = """echo "############ PHASE 3 - VERIFY ############"
S11LOG="$(mktemp /tmp/s11_rldeck_XXXX.log)"
exec > >(tee "$S11LOG") 2>&1
"""

def main():
    src = F.read_text()
    counts = {"lint": src.count(OLD_LINT), "tail": src.count(OLD_TAIL), "ph3": src.count(OLD_PH3)}
    print(f"anchors: {counts}")
    if any(v != 1 for v in counts.values()):
        print("\u274c ABORT (nothing written): anchor count != 1"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK - 3 anchors unique"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, BAK)
    out = src.replace(OLD_LINT, NEW_LINT).replace(OLD_PH3, NEW_PH3).replace(OLD_TAIL, NEW_TAIL)
    out = out.replace("\\u2705", "\u2705").replace("\\u274c", "\u274c")
    F.write_text(out)
    # dedicated lint script
    (ROOT / "lint.sh").write_text("""#!/usr/bin/env bash
# lint.sh - full-tree lint on demand (moved out of session_start.sh, 198).
# Usage: ./lint.sh [--changed]   (--changed = only files in the last commit + working tree)
set -u
cd "$(git rev-parse --show-toplevel)"
if [ "${1:-}" = "--changed" ]; then
  FILES=$( (git diff --name-only HEAD; git diff --name-only --cached) | sort -u | grep '\\.py$' || true)
  [ -z "$FILES" ] && { echo "no changed .py files"; exit 0; }
  echo "== ruff (changed) =="; echo "$FILES" | xargs ruff check
  echo "== black (changed) =="; echo "$FILES" | xargs black --check
else
  echo "== ruff (full) =="; ruff check src apps
  echo "== black (full) =="; black --check .
fi
""")
    (ROOT / "lint.sh").chmod(0o755)
    print("\u2705 APPLIED patches/198 -> session_start.sh (lint out, summary in) + lint.sh created")

if __name__ == "__main__":
    main()
