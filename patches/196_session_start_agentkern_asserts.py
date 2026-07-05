#!/usr/bin/env python3
"""196: session_start.sh asserts fork files (deleted 193) -> agentkern + autopilot_codec."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "session_start.sh"
BAK = ROOT / "docs/.bak/session_start.sh.pre196.bak"
DRY = "--dry-run" in sys.argv

OLD_FILES = """  apps/rldeck/api/services/autopilot/agent_types.py \\
  apps/rldeck/api/services/autopilot/codec.py \\
  apps/rldeck/api/services/autopilot/store/store_db.py \\
  apps/rldeck/api/services/autopilot/store/history.py \\"""
NEW_FILES = """  apps/rldeck/api/services/autopilot_codec.py \\
  "$HOME/Progs/craftwerk/agentkern/store_db.py" \\
  "$HOME/Progs/craftwerk/agentkern/session_store.py" \\
  "$HOME/Progs/craftwerk/agentkern/ai_client.py" \\"""

OLD_ASSERTS = """at  = imp("apps.rldeck.api.services.autopilot.agent_types")
(ok if at and all(hasattr(at,n) for n in ("UserMessage","AssistantMessage","ToolResultMessage","ToolCall")) else bad)("autopilot.agent_types dataclasses present")
cdc = imp("apps.rldeck.api.services.autopilot.codec")
(ok if cdc and hasattr(cdc,"convert_to_llm") and hasattr(cdc,"from_llm_dict") else bad)("autopilot.codec convert_to_llm/from_llm_dict present")
sdb = imp("apps.rldeck.api.services.autopilot.store.store_db")
(ok if sdb and hasattr(sdb,"connect") and hasattr(sdb,"db_path") else bad)("autopilot.store.store_db connect/db_path present")
hst = imp("apps.rldeck.api.services.autopilot.store.history")
(ok if hst and all(hasattr(hst,n) for n in ("save_turns","load_turns","rename_session","list_sessions")) else bad)("autopilot.store.history save/load/rename/list present")"""
NEW_ASSERTS = """at  = imp("agentkern.agent_types")
(ok if at and all(hasattr(at,n) for n in ("UserMessage","AssistantMessage","ToolResultMessage","ToolCall")) else bad)("agentkern.agent_types dataclasses present")
cdc = imp("apps.rldeck.api.services.autopilot_codec")
(ok if cdc and hasattr(cdc,"convert_to_llm") and hasattr(cdc,"from_llm_dict") else bad)("autopilot_codec convert_to_llm/from_llm_dict present (H4 relocation)")
sdb = imp("agentkern.store_db")
(ok if sdb and hasattr(sdb,"connect") and hasattr(sdb,"db_path") else bad)("agentkern.store_db connect/db_path present")
sst = imp("agentkern.session_store")
(ok if sst and all(hasattr(sst,n) for n in ("save_turns","load_turns","rename_session","list_sessions")) else bad)("agentkern.session_store save/load/rename/list present")
cmp_ = imp("agentkern.store_compaction")
(ok if cmp_ and hasattr(cmp_,"load_active_context") and hasattr(cmp_,"history_ui") else bad)("agentkern.store_compaction load_active_context/history_ui present")"""

def main():
    src = F.read_text()
    n1, n2 = src.count(OLD_FILES), src.count(OLD_ASSERTS)
    print(f"anchors: KEY FILES block x{n1}, import-assert block x{n2}")
    if n1 != 1 or n2 != 1:
        print("\u274c ABORT (nothing written): anchor count != 1"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK - both anchors unique"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, BAK)
    F.write_text(src.replace(OLD_FILES, NEW_FILES).replace(OLD_ASSERTS, NEW_ASSERTS))
    print("\u2705 APPLIED patches/196 -> session_start.sh (fork -> agentkern asserts)")

if __name__ == "__main__":
    main()
