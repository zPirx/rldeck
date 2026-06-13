#!/usr/bin/env python3
"""010: READ_FIRST - add s2.2 live-frontend/hot-reload (server stays up) + heredoc-over-artifact rule (s1) + scar (gotcha: .md merge-patch, each anchor must match once)."""
import sys
from pathlib import Path

ROOT   = Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs/READ_FIRST_CLAUDE.md"
BAKDIR = ROOT / "docs/.bak"
BAK    = BAKDIR / "READ_FIRST_CLAUDE.md.pre010.bak"
OK     = "\u2713"

S22 = (
    "not built. Until then, the running server IS the seam.\n\n"
    "### 2.2 LIVE FRONTEND / HOT-RELOAD - the server STAYS UP (HARD)\n"
    "- The dev stack runs in the background and STAYS RUNNING during patching: backend\n"
    "  uvicorn :8000 (reload ON by default), Vite :5173 (HMR). A heredoc only writes files\n"
    "  to disk; the server reloads itself. Never tell the human to stop/start it for an edit.\n"
    "- Frontend edits (.ts/.tsx/.css): Vite HMR applies on save - no restart. EXCEPTION: a\n"
    "  patch that ADDS/REMOVES an npm dep needs ONE Vite restart (dep pre-bundling) - flag it.\n"
    "- Backend edits (.py): uvicorn auto-reloads. EXCEPTION: --no-reload, or a change to the\n"
    "  entrypoint / lifespan / import-time wiring -> manual restart - flag it.\n"
    "- EVERY patch delivery STATES the server action in one line: \"server keeps running\" OR\n"
    "  \"restart Vite/uvicorn once (<reason>)\". Never leave it implicit."
)

EDITS = [
    ("not built. Until then, the running server IS the seam.", S22),
    ("= an inline ARTIFACT; the human saves it.",
     "= a single-clipboard `cat > path << 'EOF'` heredoc the human pastes ONCE (full file body inside; single-quoted EOF, so TSX backticks + ${...} stay literal). Inline ARTIFACT only when the body cannot be heredoc'd safely."),
    ("until it answers before hitting endpoints (s2.1 testing).",
     "until it answers before hitting endpoints (s2.1 testing).\n- A full file shipped as an artifact (\"save this file\") instead of a single-paste `cat > file << 'EOF'` heredoc made the handoff confusing - deliver rewrites as heredocs too (s1)."),
]

def abort(m):
    print("ABORT (nothing written): " + m); sys.exit(1)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists(): abort("no .bak: " + str(BAK))
        TARGET.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print(OK + " REVERTED " + str(TARGET.relative_to(ROOT)) + " from " + BAK.name); return
    if not TARGET.exists(): abort("target missing: " + str(TARGET))
    text = TARGET.read_text(encoding="utf-8")
    if "2.2 LIVE FRONTEND" in text: abort("already applied (s2.2 present)")
    new = text
    for old, repl in EDITS:
        n = new.count(old)
        if n != 1: abort("anchor count " + str(n) + " != 1 for: " + old[:46])
        new = new.replace(old, repl)
    if mode == "--dry-run":
        print(OK + " DRY RUN OK: 3 anchors matched (s2.2 + s1 rule + s14 scar) in " + str(TARGET.relative_to(ROOT))); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(text, encoding="utf-8")
    TARGET.write_text(new, encoding="utf-8")
    print(OK + " APPLIED: +s2.2, s1 heredoc rule, s14 scar in " + str(TARGET.relative_to(ROOT)) + " (.bak -> " + str(BAK.relative_to(ROOT)) + ")")

if __name__ == "__main__":
    main()
