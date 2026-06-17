#!/usr/bin/env python3
"""079: history_ui compaction items carry folded_tokens (sum of folded raw) + summary_tokens, for the 'Nk->Mk' header."""
import sys, ast, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
TARGET  = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"
BAK_DIR = ROOT / "docs/.bak"
BAK     = BAK_DIR / "store_compaction.py.pre079.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

OLD = (
    '            out.append({"seq": sort_key, "kind": "compaction",\n'
    '                        "role": "compaction", "content": body or "",\n'
    '                        "covers_from_seq": cf, "covers_to_seq": ct,\n'
    '                        "level": level})'
)
NEW = (
    '            _ft = c.execute(\n'
    '                "SELECT COALESCE(SUM(LENGTH(t.content)),0) "\n'
    '                "FROM chat_turns t JOIN events e ON e.id = t.event_id "\n'
    '                "WHERE e.session_id = ? AND e.seq BETWEEN ? AND ? "\n'
    '                "AND COALESCE(t.in_context,1) = 0",\n'
    '                (session_id, cf if cf is not None else -1,\n'
    '                 ct if ct is not None else (1 << 62))).fetchone()[0]\n'
    '            out.append({"seq": sort_key, "kind": "compaction",\n'
    '                        "role": "compaction", "content": body or "",\n'
    '                        "covers_from_seq": cf, "covers_to_seq": ct,\n'
    '                        "level": level,\n'
    '                        "folded_tokens": int(_ft or 0) // 4,\n'
    '                        "summary_tokens": len(body or "") // 4})'
)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak at {BAK}"); return
        shutil.copy2(BAK, TARGET); print(f"{CHECK} REVERTED {TARGET.name}"); return

    src = TARGET.read_text()
    got = src.count(OLD)
    if got != 1:
        print(f"{CROSS} ABORT (nothing written): append anchor x{got}, expected x1"); return
    out = src.replace(OLD, NEW, 1)
    try:
        ast.parse(out)
    except SyntaxError as e:
        print(f"{CROSS} ABORT (nothing written): ast.parse: {e}"); return

    if mode == "--dry-run":
        print(f"{GLASS} dry-run: 1 anchor matched, ast.parse OK (+folded_tokens/summary_tokens)")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK); TARGET.write_text(out)
    print(f"{CHECK} APPLIED {TARGET.name}: compaction token counts (.bak -> {BAK.name})")

if __name__ == "__main__":
    main()
