#!/usr/bin/env python3
"""081: agent-authored compaction title. Summarizer emits 'TITLE: ...' first line; history_ui peels it into a title field (clean body kept); container header shows it. Existing titleless folds -> 'Compacted'. Multi-file."""
import sys, ast, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
BAK_DIR = ROOT / "docs/.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

MANAGER = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
STORE   = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"
PANEL   = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"

PROMPT_OLD = '''            prompt = ("Summarize the following conversation history. Focus "
                      "strictly on: 1) the user's original goal 2) decisions "
                      "made 3) current progress 4) important context "
                      "discovered.\\n\\nCONVERSATION:\\n" + text)'''
PROMPT_NEW = '''            prompt = ("Summarize the following conversation history. Begin "
                      "your response with a single line 'TITLE: ' followed by a "
                      "3-5 word title, then a blank line, then the summary. Focus "
                      "strictly on: 1) the user's original goal 2) decisions "
                      "made 3) current progress 4) important context "
                      "discovered.\\n\\nCONVERSATION:\\n" + text)'''

STORE_OLD = '''            _ft = c.execute(
                "SELECT COALESCE(SUM(LENGTH(t.content)),0) "
                "FROM chat_turns t JOIN events e ON e.id = t.event_id "
                "WHERE e.session_id = ? AND e.seq BETWEEN ? AND ? "
                "AND COALESCE(t.in_context,1) = 0",
                (session_id, cf if cf is not None else -1,
                 ct if ct is not None else (1 << 62))).fetchone()[0]
            out.append({"seq": sort_key, "kind": "compaction",
                        "role": "compaction", "content": body or "",
                        "covers_from_seq": cf, "covers_to_seq": ct,
                        "level": level,
                        "folded_tokens": int(_ft or 0) // 4,
                        "summary_tokens": len(body or "") // 4})'''
STORE_NEW = '''            _ft = c.execute(
                "SELECT COALESCE(SUM(LENGTH(t.content)),0) "
                "FROM chat_turns t JOIN events e ON e.id = t.event_id "
                "WHERE e.session_id = ? AND e.seq BETWEEN ? AND ? "
                "AND COALESCE(t.in_context,1) = 0",
                (session_id, cf if cf is not None else -1,
                 ct if ct is not None else (1 << 62))).fetchone()[0]
            _title = None
            _b = body or ""
            _parts = _b.split("\\n", 1)
            if _parts and _parts[0].strip().upper().startswith("TITLE:"):
                _title = _parts[0].split(":", 1)[1].strip()
                _b = _parts[1].lstrip("\\n") if len(_parts) > 1 else ""
            out.append({"seq": sort_key, "kind": "compaction",
                        "role": "compaction", "content": _b,
                        "title": _title,
                        "covers_from_seq": cf, "covers_to_seq": ct,
                        "level": level,
                        "folded_tokens": int(_ft or 0) // 4,
                        "summary_tokens": len(_b) // 4})'''

IFACE_OLD = "  foldedTokens?:  number;"
IFACE_NEW = "  foldedTokens?:  number;\n  compTitle?:     string;"

PUSH_OLD = "              summaryTokens: _c.summary_tokens, foldedTokens: _c.folded_tokens });"
PUSH_NEW = ("              summaryTokens: _c.summary_tokens, foldedTokens: _c.folded_tokens,\n"
            "              compTitle: _c.title });")

HEADER_OLD = '          <span style={{ fontWeight: 600 }}>Compacted</span>'
HEADER_NEW = '          <span style={{ fontWeight: 600 }}>{msg.compTitle || "Compacted"}</span>'

FILES = [
    (MANAGER, BAK_DIR / "autopilot_manager.py.pre081.bak", True, [
        ("summarizer emits TITLE line", PROMPT_OLD, PROMPT_NEW, 1),
    ]),
    (STORE, BAK_DIR / "store_compaction.py.pre081.bak", True, [
        ("history_ui peels TITLE into title field", STORE_OLD, STORE_NEW, 1),
    ]),
    (PANEL, BAK_DIR / "AutopilotPanel.tsx.pre081.bak", False, [
        ("add compTitle to Message", IFACE_OLD, IFACE_NEW, 1),
        ("map title in restore push", PUSH_OLD, PUSH_NEW, 1),
        ("show title in container header", HEADER_OLD, HEADER_NEW, 1),
    ]),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        for target, bak, _p, _e in FILES:
            if bak.exists():
                shutil.copy2(bak, target); print(f"{CHECK} REVERTED {target.name}")
            else:
                print(f"{CROSS} no .bak for {target.name}")
        return

    staged = []
    for target, bak, is_py, edits in FILES:
        src = target.read_text(); out = src
        for label, old, new, want in edits:
            got = out.count(old)
            if got != want:
                print(f"{CROSS} ABORT (nothing written): [{target.name}] '{label}' x{got}, expected x{want}"); return
            out = out.replace(old, new, 1)
        if is_py:
            try: ast.parse(out)
            except SyntaxError as e:
                print(f"{CROSS} ABORT (nothing written): [{target.name}] ast.parse: {e}"); return
        staged.append((target, bak, src, out, len(edits)))

    if mode == "--dry-run":
        for target, _bak, src, out, n in staged:
            print(f"{GLASS} [{target.name}] {n} anchors matched, +{out.count(chr(10)) - src.count(chr(10))} lines")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    for target, bak, _src, out, n in staged:
        shutil.copy2(target, bak); target.write_text(out)
        print(f"{CHECK} APPLIED {target.name}: {n} edits (.bak -> {bak.name})")

if __name__ == "__main__":
    main()
