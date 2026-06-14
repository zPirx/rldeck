#!/usr/bin/env python3
"""Port 2b-ii: wire the durable spine into AutopilotManager (dict-native loop preserved).
append_message->save_turns; __init__->resume most-recent session; clear_history rotates id;
+ load_store_session / list_store_sessions. GOTCHA: agent_types used only at persist/LLM edge."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT  = ROOT / "apps" / "rldeck" / "api" / "services" / "autopilot_manager.py"
BAK  = ROOT / "docs" / ".bak" / "autopilot_manager.py.pre021.bak"
CHK  = "\u2713"
DRY  = "--dry-run" in sys.argv
REV  = "--revert" in sys.argv

def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)

if REV:
    if not BAK.exists(): abort("no .bak at %s" % BAK)
    TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
    print("REVERTED - restored autopilot_manager.py from %s" % BAK.name); sys.exit(0)

src = TGT.read_text(encoding="utf-8")
orig_lines = src.count(chr(10))

EDITS = [
    ("logger = logging.getLogger(__name__)\n",
     "logger = logging.getLogger(__name__)\n\n"
     "from apps.rldeck.api.services.autopilot.codec import convert_to_llm, from_llm_dict\n"
     "from apps.rldeck.api.services.autopilot.store.history import (\n"
     "    save_turns, load_turns, list_sessions as _store_list_sessions,\n"
     ")\n"),
    ("        self._guardrails: Dict[str, Any] = self._load_guardrails()\n"
     "        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)\n",
     "        self._guardrails: Dict[str, Any] = self._load_guardrails()\n"
     "        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)\n"
     "        # patch021: durable spine session id + resume most-recent on boot\n"
     "        self._session_id: str = \"default\"\n"
     "        self._restore_from_store()\n"),
    ("    def append_message(self, message: Dict[str, Any]) -> None:\n"
     "        self._session_history.append(message)\n",
     "    def append_message(self, message: Dict[str, Any]) -> None:\n"
     "        self._session_history.append(message)\n"
     "        try:\n"
     "            save_turns([from_llm_dict(message)], self._session_id)\n"
     "        except Exception as e:\n"
     "            logger.warning(\"[spine] save_turns failed (session=%s): %s\", self._session_id, e)\n"),
    ("    def clear_history(self) -> None:\n"
     "        self._session_history = []\n"
     "        self._last_prompt_tokens = 0  # patch007\n",
     "    def clear_history(self) -> None:\n"
     "        self._session_history = []\n"
     "        self._last_prompt_tokens = 0  # patch007\n"
     "        # patch021: append-only - old turns stay in the store; fresh session id\n"
     "        self._session_id = f\"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}\"\n"),
    ("    def save_session(self, name: Optional[str] = None) -> str:\n",
     "    # -- Durable spine sessions (autopilot_store.db) --------------------------\n"
     "    def _restore_from_store(self) -> None:\n"
     "        \"\"\"On boot, resume the most-recent stored session (or 'default').\"\"\"\n"
     "        try:\n"
     "            sessions = _store_list_sessions()\n"
     "            self._session_id = sessions[0] if sessions else \"default\"\n"
     "            if sessions:\n"
     "                self._session_history = convert_to_llm(load_turns(self._session_id))\n"
     "                self._last_prompt_tokens = 0\n"
     "                logger.info(\"[spine] resumed session=%s (%d turns)\",\n"
     "                            self._session_id, len(self._session_history))\n"
     "        except Exception as e:\n"
     "            logger.warning(\"[spine] restore skipped: %s\", e)\n"
     "            self._session_id = \"default\"\n"
     "\n"
     "    def load_store_session(self, session_id: str) -> List[Dict[str, Any]]:\n"
     "        \"\"\"Switch to a stored session and reload its history into memory.\"\"\"\n"
     "        self._session_id = session_id\n"
     "        self._session_history = convert_to_llm(load_turns(session_id))\n"
     "        self._last_prompt_tokens = 0\n"
     "        return self._session_history\n"
     "\n"
     "    def list_store_sessions(self) -> List[str]:\n"
     "        try:\n"
     "            return _store_list_sessions()\n"
     "        except Exception:\n"
     "            return []\n"
     "\n"
     "    def save_session(self, name: Optional[str] = None) -> str:\n"),
]

for old, new in EDITS:
    n = src.count(old)
    if n != 1: abort("anchor x%d (want 1): %r" % (n, old[:54]))
    src = src.replace(old, new, 1)

try: ast.parse(src)
except SyntaxError as e: abort("ast.parse: %s" % e)

if DRY:
    print("would rewrite autopilot_manager.py: 5 edits, +%d lines" % (src.count(chr(10)) - orig_lines))
    print(CHK + " DRY RUN OK"); sys.exit(0)

BAK.parent.mkdir(parents=True, exist_ok=True)
BAK.write_text(TGT.read_text(encoding="utf-8"), encoding="utf-8")
TGT.write_text(src, encoding="utf-8")
print("APPLIED - autopilot_manager.py: 5 edits, +%d lines (.bak -> %s)"
      % (src.count(chr(10)) - orig_lines, BAK.name))
