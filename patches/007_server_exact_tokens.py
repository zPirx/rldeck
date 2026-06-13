#!/usr/bin/env python3
"""patch007: server-exact prompt_tokens - adapter include_usage, loop capture, manager prefers it."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
CHK, X = "\u2713", "\u2717"

EDITS = [
    # --- adapter: request usage + emit the trailing usage chunk ---
    ("src/services/llm/adapters/llama_cpp_adapter.py",
     '            "stream": True,\n'
     '        }\n',
     '            "stream": True,\n'
     '            "stream_options": {"include_usage": True},\n'
     '        }\n'),
    ("src/services/llm/adapters/llama_cpp_adapter.py",
     '                            if data.get("choices"):\n'
     '                                delta = data["choices"][0].get("delta", {})\n'
     '                                yield delta\n',
     '                            if data.get("choices"):\n'
     '                                delta = data["choices"][0].get("delta", {})\n'
     '                                yield delta\n'
     '                            if data.get("usage"):\n'
     '                                # patch007: emit trailing usage chunk (empty choices)\n'
     '                                yield {"usage": data["usage"]}\n'),
    # --- router loop: capture prompt_tokens off the usage delta ---
    ("apps/rldeck/api/routers/autopilot.py",
     '                # Finish reason\n'
     '                if delta.get("finish_reason"):\n'
     '                    finish_reason = delta["finish_reason"]\n',
     '                # Finish reason\n'
     '                if delta.get("finish_reason"):\n'
     '                    finish_reason = delta["finish_reason"]\n'
     '\n'
     '                # patch007: server-exact prompt token count (trailing usage chunk)\n'
     '                if delta.get("usage"):\n'
     '                    try:\n'
     '                        manager.record_prompt_tokens(delta["usage"].get("prompt_tokens"))\n'
     '                    except Exception:\n'
     '                        pass\n'),
    # --- manager: store + prefer the exact count, reset on clear/load ---
    ("apps/rldeck/api/services/autopilot_manager.py",
     '        self._pending_confirmation: Optional[Dict[str, Any]] = None\n',
     '        self._pending_confirmation: Optional[Dict[str, Any]] = None\n'
     '        self._last_prompt_tokens: int = 0  # patch007: server-exact prompt_tokens (last turn)\n'),
    ("apps/rldeck/api/services/autopilot_manager.py",
     '        return {\n'
     '            "system_prompt": sys_toks,\n'
     '            "conversation":  chat_toks,\n'
     '            "total":         sys_toks + chat_toks,\n'
     '        }\n',
     '        _exact = getattr(self, "_last_prompt_tokens", 0) or 0\n'
     '        return {\n'
     '            "system_prompt": sys_toks,\n'
     '            "conversation":  chat_toks,\n'
     '            "estimate_total": sys_toks + chat_toks,\n'
     '            "server_exact":  _exact or None,\n'
     '            "total":         _exact or (sys_toks + chat_toks),\n'
     '            "source":        "server_exact" if _exact else "estimate",\n'
     '        }\n'
     '\n'
     '    def record_prompt_tokens(self, n: Any) -> None:\n'
     '        """patch007: store the server exact prompt_tokens from the last\n'
     '        completion usage chunk. estimate_tokens prefers it (it includes the\n'
     '        chat-template + tool-schema overhead the estimate cannot see). Reset\n'
     '        on clear_history / load_session."""\n'
     '        try:\n'
     '            n = int(n)\n'
     '            if n > 0:\n'
     '                self._last_prompt_tokens = n\n'
     '        except (TypeError, ValueError):\n'
     '            pass\n'),
    ("apps/rldeck/api/services/autopilot_manager.py",
     '    def clear_history(self) -> None:\n'
     '        self._session_history = []\n',
     '    def clear_history(self) -> None:\n'
     '        self._session_history = []\n'
     '        self._last_prompt_tokens = 0  # patch007\n'),
    ("apps/rldeck/api/services/autopilot_manager.py",
     '        self._session_history = payload.get("history", [])\n'
     '        saved_prompt = payload.get("system_prompt")\n',
     '        self._session_history = payload.get("history", [])\n'
     '        self._last_prompt_tokens = 0  # patch007: prior-session count is meaningless\n'
     '        saved_prompt = payload.get("system_prompt")\n'),
]

mode = "dry" if "--dry-run" in sys.argv else ("revert" if "--revert" in sys.argv else "apply")

files = {}
for path, old, new in EDITS:
    files.setdefault(path, []).append((old, new))

if mode == "revert":
    n = 0
    for path in files:
        b = BAK / (Path(path).name + ".pre007.bak")
        if b.exists():
            (ROOT / path).write_text(b.read_text(encoding="utf-8"), encoding="utf-8")
            n += 1; print("  restored", path)
    print(CHK + " REVERTED (%d file(s))" % n); sys.exit(0)

BAK.mkdir(parents=True, exist_ok=True)
staged = {}
for path, edits in files.items():
    f = ROOT / path
    if not f.exists():
        print(X + " ABORT (nothing written): missing %s" % path); sys.exit(1)
    text = f.read_text(encoding="utf-8")
    for old, new in edits:
        c = text.count(old)
        if c != 1:
            print(X + " ABORT (nothing written): anchor in %s matched %d times (need 1)" % (path, c)); sys.exit(1)
        text = text.replace(old, new, 1)
    try:
        ast.parse(text)
    except SyntaxError as e:
        print(X + " ABORT (nothing written): %s would not parse: %s" % (path, e)); sys.exit(1)
    staged[path] = text

if mode == "dry":
    for path in staged:
        print("  ok  %s (%d edit(s), parses)" % (path, len(files[path])))
    print(CHK + " DRY RUN OK"); sys.exit(0)

for path, text in staged.items():
    f = ROOT / path
    (BAK / (Path(path).name + ".pre007.bak")).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    f.write_text(text, encoding="utf-8")
    print("  patched %s (.bak in docs/.bak/)" % path)
print(CHK + " APPLIED (3 files: adapter usage + loop capture + manager prefers server-exact)")
