#!/usr/bin/env python3
"""patch062: header TokenCounter was refreshKey-only (missed panel evicts/compaction) -> add a 5s poll so it's live; drop the ~ (server-exact now) and fix the 'tokensens' typo. .tsx: anchor-count validated, HMR-verified."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak" / "AutopilotPanel.tsx.pre062.bak"

E1_ANCHOR = 'fetch(`${AP_BASE}/context`).then(r => r.json()).then(d => setTokens(d.tokens)).catch(() => {});'
E1_NEW = ('const load = () => fetch(`${AP_BASE}/context`).then(r => r.json()).then(d => setTokens(d.tokens)).catch(() => {});\n'
          '    load();\n'
          '    const _id = window.setInterval(load, 5000);\n'
          '    return () => window.clearInterval(_id);')

E2_ANCHOR = '~{tokens.total.toLocaleString()} tokensens'
E2_NEW = '{tokens.total.toLocaleString()} tokens'

E3_ANCHOR = 'System: ~${tokens.system_prompt}'
E3_NEW = 'System: ${tokens.system_prompt}'

E4_ANCHOR = 'Chat: ~${tokens.conversation}'
E4_NEW = 'Chat: ${tokens.conversation}'

EDITS = [("E1_poll", E1_ANCHOR, E1_NEW), ("E2_body", E2_ANCHOR, E2_NEW),
         ("E3_title_sys", E3_ANCHOR, E3_NEW), ("E4_title_chat", E4_ANCHOR, E4_NEW)]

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
        print(f"{CHECK} REVERTED AutopilotPanel.tsx from {BAK.name}")
        return

    src = TARGET.read_text()
    if "window.setInterval(load, 5000)" in src:
        print(f"{CROSS} ABORT (nothing written): poll already present (idempotent guard)")
        return

    new = src
    for name, anchor, repl in EDITS:
        c = new.count(anchor)
        if c != 1:
            print(f"{CROSS} ABORT (nothing written): {name} anchor count {c} != 1")
            return
        new = new.replace(anchor, repl, 1)

    added = new.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print(f"{GLASS} dry-run: 4 anchors matched once (poll + drop-tilde + typo fix, +{added} lines)")
        print(f"{CHECK} DRY RUN OK")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TARGET.write_text(new)
    print(f"{CHECK} APPLIED: header counter now polls /context every 5s; '~' dropped; 'tokensens' fixed (+{added} lines); backup {BAK.name}")


if __name__ == "__main__":
    main()
