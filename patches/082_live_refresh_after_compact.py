#!/usr/bin/env python3
"""082: rebuild the chat after a manual compact (no page reload) - extract restore into reloadHistory(), call on mount + after compact-now."""
import sys, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
TARGET  = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK_DIR = ROOT / "docs/.bak"
BAK     = BAK_DIR / "AutopilotPanel.tsx.pre082.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

OPEN_OLD = "  useEffect(() => {\n    Promise.all(["
OPEN_NEW = "  const reloadHistory = useCallback(() => {\n    Promise.all(["

CLOSE_OLD = (
    '        else setMessages([{ id: uid(), role: "system", content: "Connected - autopilot ready." }]);\n'
    "      })\n"
    "      .catch(() => {});\n"
    "  }, []);"
)
CLOSE_NEW = (
    '        else setMessages([{ id: uid(), role: "system", content: "Connected - autopilot ready." }]);\n'
    "      })\n"
    "      .catch(() => {});\n"
    "  }, []);\n"
    "\n"
    "  useEffect(() => { reloadHistory(); }, [reloadHistory]);"
)

CB_OLD = 'setTokenRefresh(n => n + 1); window.dispatchEvent(new Event("autopilot-activity")); }} />'
CB_NEW = 'setTokenRefresh(n => n + 1); window.dispatchEvent(new Event("autopilot-activity")); reloadHistory(); }} />'

EDITS = [
    ("restore -> reloadHistory useCallback", OPEN_OLD, OPEN_NEW, 1),
    ("call reloadHistory on mount", CLOSE_OLD, CLOSE_NEW, 1),
    ("refresh chat after compact-now", CB_OLD, CB_NEW, 1),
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
        print(f"{GLASS} dry-run: 3/3 anchors matched (tsx via Vite)")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK); TARGET.write_text(out)
    print(f"{CHECK} APPLIED {TARGET.name}: 3 edits (.bak -> {BAK.name})")

if __name__ == "__main__":
    main()
