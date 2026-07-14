#!/usr/bin/env bash
# session_start.sh - rldeck checkout hygiene. Three gated phases:
#   1) GIT   2) CLEAN docs/.bak   3) VERIFY (paths + ROADMAP s11 reconcile)
# Cheap-verify (ROADMAP 0.6): NO TensorFlow, NO GPU, NO training, NO full pytest.
# Resolves root via git toplevel. ACTIVATES conda env rldeck_gpu (ruff/black/python
# live there) and LEAVES IT ACTIVE; never deactivates.
set -u
ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
cd "$ROOT" || { echo "not a git repo"; exit 1; }

# Activate the dev env so ruff/black/python resolve; leave it on (do not deactivate).
set +u
if command -v conda >/dev/null 2>&1; then
  CB="$(conda info --base 2>/dev/null)"
  [ -n "$CB" ] && [ -f "$CB/etc/profile.d/conda.sh" ] && . "$CB/etc/profile.d/conda.sh"
  if conda activate rldeck_gpu 2>/dev/null; then echo ">> activated conda env: rldeck_gpu"
  else echo "   !! could not activate rldeck_gpu (continuing with: ${CONDA_DEFAULT_ENV:-none})"; fi
else
  echo "   !! conda not on PATH - using current python/ruff"
fi
set -u

PY="$(command -v python || command -v python3)"
ARG_MSG="${1:-}"
pause() { read -rp "$1 [y/N] " a; [ "$a" = "y" ] || [ "$a" = "Y" ]; }

echo "############ PHASE 1 - GIT ############"
echo ">> conda env: ${CONDA_DEFAULT_ENV:-<none>} (expected: rldeck_gpu)"
[ "${CONDA_DEFAULT_ENV:-}" = "rldeck_gpu" ] || echo "   !! rldeck_gpu not active - activate before building"
git status -sb; echo
DIRTY=$(git status --porcelain | wc -l)
if [ "$DIRTY" -eq 0 ]; then
  echo ">> Tree CLEAN."
else
  git diff --stat HEAD; echo
  echo ">> $DIRTY uncommitted."
  if pause ">> Stage ALL + commit?"; then
    git add -A; git status -s; echo
    MSG="$ARG_MSG"; [ -z "$MSG" ] && read -rp ">> Commit message: " MSG
    [ -z "$MSG" ] && MSG="session checkout"
    git commit -m "$MSG" || { echo "!! commit failed - STOPPING"; exit 1; }
  else echo "!! Declined - cleanup unsafe with uncommitted work. STOPPING."; exit 0; fi
fi
echo

echo "############ PHASE 2 - CLEANUP (docs/.bak patch backups) ############"
mapfile -t BAKS < <(find docs/.bak -type f -name '*.bak*' 2>/dev/null)
if [ "${#BAKS[@]}" -eq 0 ]; then echo ">> No patch .bak files."
else
  printf '   %s\n' "${BAKS[@]}"
  if pause ">> Delete ALL ${#BAKS[@]} .bak?"; then
    find docs/.bak -type f -name '*.bak*' -delete; echo ">> deleted."
  else echo ">> kept."; fi
fi
echo

echo "############ PHASE 3 - VERIFY ############"
S11LOG="$(mktemp /tmp/s11_rldeck_XXXX.log)"
exec > >(tee "$S11LOG") 2>&1
echo "=== GIT ==="; git log --oneline -3; echo

echo "=== BATON (expect exactly ONE docs/FOLLOWUP_*.md) ==="
mapfile -t FUS < <(ls docs/FOLLOWUP_*.md 2>/dev/null)
if   [ "${#FUS[@]}" -eq 1 ]; then echo "  OK  baton: ${FUS[0]}"
elif [ "${#FUS[@]}" -eq 0 ]; then echo "  !!  NO baton in docs/ (owed until first checkout)"
else echo "  !!  ${#FUS[@]} batons - archive older to docs/legacy/followups/"; fi
for d in docs/legacy/followups docs/legacy/roadmaps docs/concepts; do
  [ -d "$d" ] && echo "  OK  $d/" || echo "  !!  $d/ MISSING"; done
[ -f docs/legacy/roadmaps/ROADMAP_V1.md ] && echo "  OK  ROADMAP_V1.md frozen in legacy/roadmaps/" || echo "  !!  frozen ROADMAP_V1.md missing from legacy/roadmaps/"
echo

echo "=== KEY FILES (exists? lines) ==="
for f in docs/ROADMAP_V3.md docs/READ_FIRST.md docs/USER_TODO.md \
  docs/concepts/experiment-intelligence.md \
  patches/README_patches.md \
  src/config/schema.py src/utils/metadata_manager.py src/utils/conflict_evaluator.py \
  src/services/llm/llm_connector.py apps/rldeck/api/services/autopilot_manager.py \
  apps/rldeck/api/services/autopilot_codec.py \
  "$HOME/Progs/craftwerk/agentkern/store_db.py" \
  "$HOME/Progs/craftwerk/agentkern/session_store.py" \
  "$HOME/Progs/craftwerk/agentkern/ai_client.py" \
  apps/rldeck/api/routers/autopilot.py \
  pyproject.toml \
  src/core/component_registry.py src/core/preset_manager.py \
  src/utils/llm_tool_generator.py src/services/llm/preset_generator.py \
  src/training/base_trainer.py src/training/session_builder.py src/training/events.py \
  src/training/metrics_manager.py src/training/output_manager.py \
  apps/rldeck/api/main.py apps/rldeck/api/services/training_manager.py \
  apps/rldeck/api/websockets/metrics_ws.py \
  rldeck_engine/Cargo.toml rldeck_engine/src/lib.rs \
  frontend/src/App.tsx frontend/src/components/workshop/AutopilotPanel.tsx \
  frontend/package.json ; do
  if [ -f "$f" ]; then printf "  OK  %5s  %s\n" "$(wc -l < "$f")" "$f"
  else                 printf "  ??  %5s  %s\n" "-" "$f"; fi
done
echo

# LINT moved to ./lint.sh (198) - full-tree black/ruff made every checkout slow.

echo "=== TF-FREE IMPORT ASSERTS (cheap verify) ==="
"$PY" - <<'PYEOF'
import importlib, sys
ok  = lambda m: print(f"  OK  {m}")
bad = lambda m: print(f"  !!  {m}")
def imp(name):
    try: return importlib.import_module(name)
    except Exception as e: bad(f"{name}  (import FAILED: {type(e).__name__}: {e})"); return None
sch = imp("src.config.schema")
if sch:
    rc = getattr(sch, "RunConfig", None)
    (ok if rc is not None and hasattr(rc, "model_fields") else bad)("src.config.schema.RunConfig is a pydantic model")
imp("src.utils.metadata_manager")
imp("src.utils.conflict_evaluator")
imp("src.services.llm.llm_connector")
apm = imp("apps.rldeck.api.services.autopilot_manager")
AM = getattr(apm, "AutopilotManager", None) if apm else None
if apm:
    (ok if AM and hasattr(AM, "execute_tool") else bad)("AutopilotManager.execute_tool present (the ONE gate)")
    (ok if getattr(apm, "TOOL_SCHEMAS", None) else bad)("TOOL_SCHEMAS present")
# --- autopilot spine (patches 020-024) ---
at  = imp("agentkern.agent_types")
(ok if at and all(hasattr(at,n) for n in ("UserMessage","AssistantMessage","ToolResultMessage","ToolCall")) else bad)("agentkern.agent_types dataclasses present")
cdc = imp("apps.rldeck.api.services.autopilot_codec")
(ok if cdc and hasattr(cdc,"convert_to_llm") and hasattr(cdc,"from_llm_dict") else bad)("autopilot_codec convert_to_llm/from_llm_dict present (H4 relocation)")
sdb = imp("agentkern.store_db")
(ok if sdb and hasattr(sdb,"connect") and hasattr(sdb,"db_path") else bad)("agentkern.store_db connect/db_path present")
sst = imp("agentkern.session_store")
(ok if sst and all(hasattr(sst,n) for n in ("save_turns","load_turns","rename_session","list_sessions")) else bad)("agentkern.session_store save/load/rename/list present")
cmp_ = imp("agentkern.store_compaction")
(ok if cmp_ and hasattr(cmp_,"load_active_context") and hasattr(cmp_,"history_ui") else bad)("agentkern.store_compaction load_active_context/history_ui present")
if AM:
    (ok if all(hasattr(AM,n) for n in ("save_current_session_as","load_store_session","list_store_sessions")) else bad)("AutopilotManager spine session methods present")
(bad if "tensorflow" in sys.modules else ok)("no TensorFlow imported (cheap verify held)")
PYEOF
echo

echo "=== SCHEMA IN SOURCE (sqlite tables defined) ==="
grep -q "CREATE TABLE IF NOT EXISTS presets"        src/utils/metadata_manager.py && echo "  OK  presets table defined"       || echo "  !!  presets table missing"
grep -q "CREATE TABLE IF NOT EXISTS training_runs"  src/utils/metadata_manager.py && echo "  OK  training_runs table defined" || echo "  !!  training_runs table missing"
[ -f data/db/autopilot_store.db ] && echo "  OK  autopilot_store.db present" || echo "  --  autopilot_store.db not yet created (runtime)"
echo

echo "=== SPINE ENDPOINTS + sessions (V2 baseline) ==="
grep -q '@router.get("/history")' apps/rldeck/api/routers/autopilot.py && echo "  OK  GET /api/autopilot/history present"        || echo "  !!  /history endpoint missing"
grep -q "save_current_session_as"  apps/rldeck/api/routers/autopilot.py && echo "  OK  /session/save -> spine (save_current_session_as)" || echo "  !!  /session/save not spine-backed"
grep -q "list_store_sessions"      apps/rldeck/api/routers/autopilot.py && echo "  OK  /session -> spine (list_store_sessions)"    || echo "  !!  /session not spine-backed"
echo

echo "=== ONE-GATE + NEGATIVE checks (still-unbuilt = expected) ==="
grep -q "def execute_tool" apps/rldeck/api/services/autopilot_manager.py && echo "  OK  single execute_tool gate" || echo "  !!  execute_tool gate not found"
grep -q "agent_actions" src/utils/metadata_manager.py 2>/dev/null \
  && echo "  !!  UNEXPECTED agent_actions table (Phase 4 unbuilt)" || echo "  OK  no agent_actions table yet (Phase 4)"
grep -rqiE "skillstore|skill_store|tool_store" apps src 2>/dev/null \
  && echo "  !!  UNEXPECTED tool/skill store (Phase 4 unbuilt)" || echo "  OK  no tool/skill store yet (Phase 4)"
grep -q "run_feature" src/utils/metadata_manager.py 2>/dev/null \
  && echo "  !!  UNEXPECTED run_feature table (Phase 3 unbuilt)" || echo "  OK  no run_feature table yet (Phase 3)"
ls apps/rldeck/api/services/analysis/ >/dev/null 2>&1 \
  && echo "  !!  UNEXPECTED analysis service (Phase 3 unbuilt)" || echo "  OK  no analysis service yet (Phase 3)"
grep -rqi "watchdog" apps/rldeck/api/services 2>/dev/null \
  && echo "  !!  UNEXPECTED watchdog (Phase 5 unbuilt)" || echo "  OK  no watchdog yet (Phase 5)"
if grep -q "_tool_update_system_prompt" apps/rldeck/api/services/autopilot_manager.py; then
  echo "  --  update_system_prompt still model-callable (Phase 4 self-prompt hole OPEN - expected)"
else
  echo "  OK  update_system_prompt no longer model-callable (Phase 4 closed)"
fi
if grep -q "generate_tool_schemas_from_module" src/utils/llm_tool_generator.py 2>/dev/null \
   && grep -q "^TOOL_SCHEMAS" apps/rldeck/api/services/autopilot_manager.py; then
  echo "  --  tool-schema DUAL source present (Phase 4 owed: adopt generator OR delete it)"
fi
echo

echo "=== RUST (advisory only - PyO3 0.21 vs py3.14 mismatch, NEVER gates) ==="
if command -v cargo >/dev/null 2>&1; then
  (cd rldeck_engine && PYO3_USE_ABI3_FORWARD_COMPATIBILITY=1 cargo check 2>&1 | tail -3) \
    || echo "  !!  cargo check failed (ROADMAP s9: PyO3/py3.14) - NON-fatal, prebuilt .so still loads"
else echo "  -- no cargo on PATH; skipping rust --"; fi
echo

echo ">> Step-zero complete. Read the docs/FOLLOWUP_*.md baton for frontier + greps."

echo ""
echo "=== WERKGUIDE MERGE STAMP ==="
WERKGUIDE="$HOME/Progs/werkguide"
RF="docs/READ_FIRST.md"
STAMP=$(grep -om1 "MERGED by werkguide [0-9a-f]*" "$RF" 2>/dev/null | awk '{ print $NF }')
CUR=$(git -C "$WERKGUIDE" rev-parse --short HEAD 2>/dev/null)
if [ -z "$STAMP" ]; then
  echo "  !!  READ_FIRST.md not merge-stamped - pre-werkguide file; re-merge owed"
elif [ "$STAMP" = "$CUR" ]; then
  echo "  OK  merge current ($CUR)"
else
  echo "  !!  stale merge ($STAMP vs $CUR) - python $WERKGUIDE/werkguide.py merge ~/Progs/rldeck"
fi
echo

echo "############ SUMMARY ############"
sleep 0.3
NOK=$(grep -c "^  OK " "$S11LOG" || true)
NBAD=$(grep -c "^  !! " "$S11LOG" || true)
NMISS=$(grep -c "^  ?? " "$S11LOG" || true)
echo "  OK: $NOK   !!: $NBAD   ??: $NMISS"
if [ "$NBAD" -eq 0 ] && [ "$NMISS" -eq 0 ]; then
  echo "✅ ALL GREEN - proceed with the baton frontier."
else
  echo "❌ ATTENTION - copy from here down and paste to the assistant:"
  grep -E "^  (!!|\?\?) " "$S11LOG"
fi
rm -f "$S11LOG"
