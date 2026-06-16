#!/usr/bin/env python3
"""patch061: estimate_tokens was blind to the ~2.6k tool-schema floor -> count it live so estimate ~= server_exact and the displayed total stops jumping when source flips."""
import sys
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
BAK = ROOT / "docs/.bak" / "autopilot_manager.py.pre061.bak"

A_ANCHOR = '        _exact = getattr(self, "_last_prompt_tokens", 0) or 0'
A_NEW = '''        _exact = getattr(self, "_last_prompt_tokens", 0) or 0
        try:
            import json as _json
            from apps.rldeck.api.services.autopilot.context.tokenizer import get_counter
            tool_toks = get_counter("qwen3").count_text(_json.dumps(TOOL_SCHEMAS))
        except Exception:
            tool_toks = 2576  # patch061: qwen3 schema-floor fallback (24 schemas)'''

B_ANCHOR = '"estimate_total": sys_toks + chat_toks,'
B_NEW = '"tools":         tool_toks,\n            "estimate_total": sys_toks + chat_toks + tool_toks,'

C_ANCHOR = '_exact or (sys_toks + chat_toks),'
C_NEW = '_exact or (sys_toks + chat_toks + tool_toks),'

EDITS = [("A_floor", A_ANCHOR, A_NEW), ("B_total", B_ANCHOR, B_NEW), ("C_total", C_ANCHOR, C_NEW)]

CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"

    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no backup at {BAK}")
            return
        TARGET.write_text(BAK.read_text())
        print(f"{CHECK} REVERTED autopilot_manager.py from {BAK.name}")
        return

    src = TARGET.read_text()
    if "tool_toks" in src:
        print(f"{CROSS} ABORT (nothing written): tool_toks already present (idempotent guard)")
        return

    new = src
    for name, anchor, repl in EDITS:
        c = new.count(anchor)
        if c != 1:
            print(f"{CROSS} ABORT (nothing written): {name} anchor count {c} != 1")
            return
        new = new.replace(anchor, repl, 1)

    try:
        ast.parse(new)
    except SyntaxError as e:
        print(f"{CROSS} ABORT (nothing written): ast.parse failed: {e}")
        return

    added = new.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print(f"{GLASS} dry-run: 3 anchors matched once; tool-schema floor folded into estimate (+{added} lines)")
        print(f"{CHECK} DRY RUN OK")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TARGET.write_text(new)
    print(f"{CHECK} APPLIED: estimate_tokens now counts the ~2.6k tool-schema floor (+{added} lines); backup {BAK.name}")


if __name__ == "__main__":
    main()
