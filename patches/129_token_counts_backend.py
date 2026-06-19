#!/usr/bin/env python3
"""129: populate per-turn token_count (count_text at save), surface it in the manifest,
and add real summary_tokens/folded_tokens to list_summaries. Backend only (frontend = 130)."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HIST = ROOT / "apps/rldeck/api/services/autopilot/store/history.py"
CLN  = ROOT / "apps/rldeck/api/services/autopilot/store/store_cleanup.py"
BAKD = ROOT / "docs/.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

EDITS = {
    HIST: [
        ("                row_role, content, thinking, tcj, details = _row_from_message(msg)",
         "                row_role, content, thinking, tcj, details = _row_from_message(msg)\n"
         "                from apps.rldeck.api.services.autopilot.context.tokenizer import count_text\n"
         '                _tok = count_text(content or "")'),
        ('                    "tool_calls_json, details, status, pinned, path) "',
         '                    "tool_calls_json, details, status, pinned, path, token_count) "'),
        ("                    \"VALUES (?,?,?,?,?,?, 'active', 0, NULL)\",",
         "                    \"VALUES (?,?,?,?,?,?, 'active', 0, NULL, ?)\","),
        ("                    (mid, row_role, content, thinking, tcj, details))",
         "                    (mid, row_role, content, thinking, tcj, details, _tok))"),
    ],
    CLN: [
        # --- context_manifest: surface token_count ---
        ('            "       COALESCE(t.pinned,0), t.status, t.evict_stub, t.content "',
         '            "       COALESCE(t.pinned,0), t.status, t.evict_stub, t.content, t.token_count "'),
        ("    for eid, seq, role, in_ctx, pinned, status, stub, content in rows:",
         "    for eid, seq, role, in_ctx, pinned, status, stub, content, tok_stored in rows:"),
        ("    seen = {}  # (len, sha1) -> lowest-seq event_id with that exact body",
         "    seen = {}  # (len, sha1) -> lowest-seq event_id with that exact body\n"
         "    from apps.rldeck.api.services.autopilot.context.tokenizer import count_text"),
        ("        dup_of = None",
         "        tok = int(tok_stored) if tok_stored is not None else (count_text(body) if body else 0)\n"
         "        dup_of = None"),
        ('            "evict_stub": stub, "preview": prev, "is_duplicate_of": dup_of,',
         '            "evict_stub": stub, "preview": prev, "is_duplicate_of": dup_of, "token_count": tok,'),
        # --- list_summaries: real folded/summary tokens ---
        ("    # Compactions panel read: segmented-compaction summaries for a session.",
         "    # Compactions panel read: segmented-compaction summaries for a session.\n"
         "    from apps.rldeck.api.services.autopilot.context.tokenizer import count_text"),
        ('            "SELECT s.event_id, s.level, s.covers_from_seq, s.covers_to_seq, s.body "',
         '            "SELECT s.event_id, s.level, s.covers_from_seq, s.covers_to_seq, s.body, "\n'
         '            "(SELECT COALESCE(SUM(t.token_count),0) FROM chat_turns t JOIN events e2 ON e2.id=t.event_id "\n'
         '            " WHERE e2.session_id=e.session_id AND e2.seq BETWEEN s.covers_from_seq AND s.covers_to_seq) AS folded_tok "'),
        ("    for eid, level, cf, ct, body in rows:",
         "    for eid, level, cf, ct, body, folded_tok in rows:"),
        ('            "preview": prev, "length": len(b),',
         '            "preview": prev, "length": len(b),\n'
         '            "summary_tokens": count_text(b), "folded_tokens": int(folded_tok or 0),'),
    ],
}

def revert():
    ok = []
    for p in (HIST, CLN):
        b = BAKD / (p.name + ".pre129.bak")
        if b.exists():
            p.write_text(b.read_text(encoding="utf-8"), encoding="utf-8"); ok.append(p.name)
    print(f"{CHECK} REVERTED {', '.join(ok)}" if ok else f"{CROSS} ABORT (nothing written): no .pre129 .bak")

def build():
    out = {}
    for p, edits in EDITS.items():
        src = p.read_text(encoding="utf-8")
        if "token_count" in src and p is HIST and "_tok = count_text" in src:
            out[p] = src; continue
        for old, _ in edits:
            n = src.count(old)
            if n != 1:
                return None, f"{p.name}: anchor count {n} != 1 for: {old.strip()[:50]}..."
        for old, new in edits:
            src = src.replace(old, new, 1)
        try:
            ast.parse(src)
        except SyntaxError as e:
            return None, f"{p.name} ast.parse: {e}"
        out[p] = src
    return out, f"history: +token_count save; store_cleanup: manifest token_count + summary/folded tokens"

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        return revert()
    out, note = build()
    if out is None:
        print(f"{CROSS} ABORT (nothing written): {note}"); return
    if mode == "--dry-run":
        print(f"{GLASS} DRY RUN OK - {note}; both files ast-parse clean"); return
    BAKD.mkdir(parents=True, exist_ok=True)
    for p in (HIST, CLN):
        (BAKD / (p.name + ".pre129.bak")).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    for p, src in out.items():
        p.write_text(src, encoding="utf-8")
    print(f"{CHECK} APPLIED 129 - {note}; .bak -> docs/.bak/*.pre129.bak")

main()
