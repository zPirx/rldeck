#!/usr/bin/env python3
"""Add 'context' as a third Workshop center mode (button + branch) rendering ContextPanel beside the others."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NN = "052"
TARGET = ROOT / "frontend/src/components/workshop/WorkshopTab.tsx"
BAK_DIR = ROOT / "docs/.bak"
BAK = BAK_DIR / f"WorkshopTab.tsx.pre{NN}.bak"

CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"

EDITS = [
    (
        'import { PresetStudio } from "@/components/studio/PresetStudio";',
        'import { PresetStudio } from "@/components/studio/PresetStudio";\nimport { ContextPanel } from "./ContextPanel";',
        "import ContextPanel",
    ),
    (
        'usePersistentState<"dashboard" | "studio">',
        'usePersistentState<"dashboard" | "studio" | "context">',
        "widen centerMode type",
    ),
    (
        'Preset Studio</button>',
        'Preset Studio</button>\n                <button\n                  className={`mode-toggle-btn ${centerMode === "context" ? "mode-toggle-btn--active" : ""}`}\n                  onClick={() => setCenterMode("context")}\n                  title="Context Management"\n                >\U0001f9e0 Context Management</button>',
        "third toggle button",
    ),
    (
        'onStopRun={handleStop}\n                />\n              ) : (',
        'onStopRun={handleStop}\n                />\n              ) : centerMode === "context" ? (\n                <ContextPanel />\n              ) : (',
        "context ternary branch",
    ),
]


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"

    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no backup {BAK}")
            return
        TARGET.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"{CHECK} REVERTED {TARGET.name} from {BAK.name}")
        return

    if not TARGET.exists():
        print(f"{CROSS} ABORT (nothing written): missing {TARGET}")
        return

    text = TARGET.read_text(encoding="utf-8")

    if 'setCenterMode("context")' in text:
        print(f"{CROSS} ABORT (nothing written): context mode already present (idempotency guard)")
        return

    for old, _new, label in EDITS:
        n = text.count(old)
        if n != 1:
            print(f"{CROSS} ABORT (nothing written): anchor '{label}' matched {n}x (expected 1)")
            return

    new_text = text
    for old, new, _label in EDITS:
        new_text = new_text.replace(old, new, 1)

    delta = new_text.count(chr(10)) - text.count(chr(10))

    if mode == "--dry-run":
        print(f"{GLASS} {CHECK} DRY RUN OK - 4 anchors matched 1x; +{delta} lines; no write")
        return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(text, encoding="utf-8")
    TARGET.write_text(new_text, encoding="utf-8")
    print(f"{CHECK} APPLIED {TARGET.name} (4 edits, +{delta} lines; .bak -> {BAK.name})")


if __name__ == "__main__":
    main()
