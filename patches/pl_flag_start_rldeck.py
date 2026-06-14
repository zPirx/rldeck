#!/usr/bin/env python3
"""Add --pl-NNN / --pl=NNN power-limit override to start_rldeck.sh (clamped to card min/max)."""
import sys, subprocess, tempfile, os
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TGT  = ROOT/"start_rldeck.sh"
BAK  = ROOT/"docs/.bak/start_rldeck.sh.prepl.bak"
CHK="\u2713"; DRY="--dry-run" in sys.argv; REV="--revert" in sys.argv
def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)
if REV:
    if not BAK.exists(): abort("no .bak at %s" % BAK)
    TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
    print("REVERTED - start_rldeck.sh from .bak"); sys.exit(0)
src = TGT.read_text(encoding="utf-8")
EDITS = [
 (r'''#   --no-gpu-tune    skip the automatic GPU power/fan tune (default: tune ON).
#   --skip-frontend  backend only.''',
  r'''#   --no-gpu-tune    skip the automatic GPU power/fan tune (default: tune ON).
#   --pl-NNN|--pl=NNN  override GPU power limit in watts; clamped to card min/max.
#   --skip-frontend  backend only.'''),
 (r'''GPU_TUNE=true
RUN_FRONTEND=true''',
  r'''GPU_TUNE=true
PL_OVERRIDE=""
RUN_FRONTEND=true'''),
 (r'''    --no-gpu-tune)   GPU_TUNE=false ;;
    --skip-frontend) RUN_FRONTEND=false ;;''',
  r'''    --no-gpu-tune)   GPU_TUNE=false ;;
    --pl-*)          PL_OVERRIDE="${arg#--pl-}" ;;
    --pl=*)          PL_OVERRIDE="${arg#--pl=}" ;;
    --skip-frontend) RUN_FRONTEND=false ;;'''),
 (r'''  echo "--- GPU tune (auto; sudo) ---"
  DESIRED_PL=350
  MAXPL="$(nvidia-smi -q -d POWER 2>/dev/null | grep -i 'Max Power Limit' | head -1 | grep -oE '[0-9]+' | head -1)"
  PL="$DESIRED_PL"
  if [ -n "${MAXPL:-}" ] && [ "$DESIRED_PL" -gt "$MAXPL" ]; then PL="$MAXPL"; echo "  ${DESIRED_PL}W > card max ${MAXPL}W -> clamping to ${MAXPL}W"; fi''',
  r'''  echo "--- GPU tune (auto; sudo) ---"
  DESIRED_PL=350
  if [ -n "$PL_OVERRIDE" ]; then
    case "$PL_OVERRIDE" in
      ''|*[!0-9]*) echo "  !! ignoring non-numeric --pl value '$PL_OVERRIDE'" ;;
      *) DESIRED_PL="$PL_OVERRIDE"; echo "  power limit requested via flag: ${DESIRED_PL}W" ;;
    esac
  fi
  MAXPL="$(nvidia-smi -q -d POWER 2>/dev/null | grep -i 'Max Power Limit' | head -1 | grep -oE '[0-9]+' | head -1)"
  MINPL="$(nvidia-smi -q -d POWER 2>/dev/null | grep -i 'Min Power Limit' | head -1 | grep -oE '[0-9]+' | head -1)"
  PL="$DESIRED_PL"
  if [ -n "${MAXPL:-}" ] && [ "$PL" -gt "$MAXPL" ]; then PL="$MAXPL"; echo "  ${DESIRED_PL}W > card max ${MAXPL}W -> clamping to ${MAXPL}W"; fi
  if [ -n "${MINPL:-}" ] && [ "$PL" -lt "$MINPL" ]; then PL="$MINPL"; echo "  ${DESIRED_PL}W < card min ${MINPL}W -> clamping to ${MINPL}W"; fi'''),
]
for old, new in EDITS:
    n = src.count(old)
    if n != 1: abort("anchor x%d (want 1): %r" % (n, old.splitlines()[0][:50]))
    src = src.replace(old, new, 1)
with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as tf:
    tf.write(src); tmp = tf.name
rc = subprocess.run(["bash", "-n", tmp]).returncode
os.unlink(tmp)
if rc != 0: abort("bash -n syntax check failed on result")
if DRY:
    print("would add --pl-NNN/--pl=NNN override + min/max clamp (4 edits)")
    print(CHK + " DRY RUN OK"); sys.exit(0)
BAK.parent.mkdir(parents=True, exist_ok=True)
BAK.write_text(TGT.read_text(encoding="utf-8"), encoding="utf-8")
TGT.write_text(src, encoding="utf-8")
os.chmod(TGT, 0o755)
print("APPLIED - start_rldeck.sh: --pl override + clamp (.bak saved)")
