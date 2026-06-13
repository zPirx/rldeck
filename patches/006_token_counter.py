#!/usr/bin/env python3
"""patch006: real token counter (Qwen3/calibrated) replaces chars//4; dict-aware count_message."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
CHK, X = "\u2713", "\u2717"

EDITS = [
    ("apps/rldeck/api/services/autopilot/context/tokenizer.py",
     '        role = getattr(m, "role", "")\n',
     '        if isinstance(m, dict):\n'
     '            # patch006: rldeck passes OpenAI-format dict messages (pre-spine).\n'
     '            # Count them with the SAME tokenizer; tool_calls carry name+arguments.\n'
     '            _r = m.get("role", "")\n'
     '            if _r == "assistant":\n'
     '                _t = self.count_text(m.get("content", "") or "")\n'
     '                for _tc in (m.get("tool_calls") or []):\n'
     '                    _fn = _tc.get("function", {}) if isinstance(_tc, dict) else {}\n'
     '                    _t += self.count_text(_fn.get("name", "")) + self.count_text(_fn.get("arguments", "") or "")\n'
     '                return _t\n'
     '            return self.count_text(str(m.get("content", "")))\n'
     '        role = getattr(m, "role", "")\n'),
    ("apps/rldeck/api/services/autopilot_manager.py",
     '    def estimate_tokens(self) -> Dict[str, int]:\n'
     '        sys_chars  = len(self._system_prompt)\n'
     '        chat_chars = sum(len(str(m.get("content", ""))) for m in self._session_history)\n'
     '        return {\n'
     '            "system_prompt": sys_chars // 4,\n'
     '            "conversation":  chat_chars // 4,\n'
     '            "total":         (sys_chars + chat_chars) // 4,\n'
     '        }\n',
     '    def estimate_tokens(self) -> Dict[str, int]:\n'
     '        # patch006: real tokenizer counts (Qwen3 vocab when cached, calibrated\n'
     '        # len/k otherwise) replacing chars//4. Counts tool_call name+args too\n'
     '        # (the old estimate ignored them). Never raises -> chars//4 fallback.\n'
     '        try:\n'
     '            from apps.rldeck.api.services.autopilot.context.tokenizer import get_counter\n'
     '            counter   = get_counter("qwen3")\n'
     '            sys_toks  = counter.count_text(self._system_prompt)\n'
     '            chat_toks = sum(counter.count_message(m) for m in self._session_history)\n'
     '        except Exception:\n'
     '            sys_toks  = len(self._system_prompt) // 4\n'
     '            chat_toks = sum(len(str(m.get("content", ""))) for m in self._session_history) // 4\n'
     '        return {\n'
     '            "system_prompt": sys_toks,\n'
     '            "conversation":  chat_toks,\n'
     '            "total":         sys_toks + chat_toks,\n'
     '        }\n'),
]

mode = "dry" if "--dry-run" in sys.argv else ("revert" if "--revert" in sys.argv else "apply")

files = {}
for path, old, new in EDITS:
    files.setdefault(path, []).append((old, new))

if mode == "revert":
    n = 0
    for path in files:
        b = BAK / (Path(path).name + ".pre006.bak")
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
    (BAK / (Path(path).name + ".pre006.bak")).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    f.write_text(text, encoding="utf-8")
    print("  patched %s (.bak in docs/.bak/)" % path)
print(CHK + " APPLIED (2 files: tokenizer dict-count + manager estimate_tokens)")
