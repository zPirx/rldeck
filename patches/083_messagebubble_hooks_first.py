#!/usr/bin/env python3
"""083: fix rules-of-hooks in MessageBubble - useMemo ran after early returns (tool/system/compaction); on list-replace (082) the hook count flipped -> crash. Move useMemo above all returns, self-contained."""
import sys, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
TARGET  = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK_DIR = ROOT / "docs/.bak"
BAK     = BAK_DIR / "AutopilotPanel.tsx.pre083.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

INSERT_OLD = "  }, [toolExpanded]);"
INSERT_NEW = (
    "  }, [toolExpanded]);\n"
    "\n"
    "  const renderedContent = React.useMemo(() => {\n"
    "    if (msg.role !== \"assistant\" || !msg.content) return null;\n"
    "    let dc = msg.content.replace(/<think>[\\s\\S]*?<\\/think>/g, \"\");\n"
    "    const _us = dc.lastIndexOf(\"<think>\");\n"
    "    if (_us !== -1) dc = dc.substring(0, _us);\n"
    "    dc = dc.trim();\n"
    "    if (!dc) return null;\n"
    "    try { if (typeof marked !== \"undefined\") return { __html: marked.parse(dc) }; } catch {}\n"
    "    return null;\n"
    "  }, [msg.role, msg.content]);"
)

REMOVE_OLD = (
    '  // Render markdown for assistant messages if marked is available\n'
    '  const renderedContent = React.useMemo(() => {\n'
    '    if (isUser || !displayContent) return null;\n'
    '    try {\n'
    '      if (typeof marked !== "undefined") {\n'
    '        return { __html: marked.parse(displayContent) };\n'
    '      }\n'
    '    } catch {}\n'
    '    return null;\n'
    '  }, [isUser, displayContent]);'
)
REMOVE_NEW = '  // renderedContent is computed at the top (all hooks run before any early return)'

EDITS = [
    ("move useMemo above early returns", INSERT_OLD, INSERT_NEW, 1),
    ("remove the misplaced useMemo", REMOVE_OLD, REMOVE_NEW, 1),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak at {BAK}"); return
        shutil.copy2(BAK, TARGET); print(f"{CHECK} REVERTED {TARGET.name}"); return

    src = TARGET.read_text(); out = src
    for label, old, new, want in EDITS:
        got = out.count(old)
        if got != want:
            print(f"{CROSS} ABORT (nothing written): '{label}' anchor x{got}, expected x{want}"); return
        out = out.replace(old, new, 1)

    if mode == "--dry-run":
        print(f"{GLASS} dry-run: 2/2 anchors matched (useMemo now hooks-first)")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK); TARGET.write_text(out)
    print(f"{CHECK} APPLIED {TARGET.name}: 2 edits (.bak -> {BAK.name})")

if __name__ == "__main__":
    main()
