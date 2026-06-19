#!/usr/bin/env python3
"""patch 101: .ap-msg-bubble font-size -> inherit (follows .ap-conversation = the Chat Font slider, like compaction does); default chat_font_size 12 -> 10."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK_DIR = ROOT / "docs/.bak"

EDITS = [
  ("frontend/src/index.css",
'''  max-width: 90%; font-size: 10px; line-height: 1.6;''',
'''  max-width: 90%; font-size: inherit; line-height: 1.6;'''),

  ("frontend/src/components/workshop/AutopilotPanel.tsx",
'''  chat_font_size: 12,''',
'''  chat_font_size: 10,'''),
]

def build():
    file_src = {}
    for rel, old, new in EDITS:
        cur = file_src.get(rel)
        if cur is None:
            cur = (ROOT / rel).read_text(encoding="utf-8")
        if old not in cur:
            return None, "%s: anchor not found (already patched or drift): %r" % (Path(rel).name, old[:46])
        if cur.count(old) != 1:
            return None, "%s: anchor matched %d times (expected 1): %r" % (Path(rel).name, cur.count(old), old[:46])
        file_src[rel] = cur.replace(old, new, 1)
    return file_src, None

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"

    if mode == "--revert":
        done = []
        for rel in {e[0] for e in EDITS}:
            b = BAK_DIR / (Path(rel).name + ".pre101_fontsync.bak")
            if b.exists():
                shutil.copy2(b, ROOT / rel); done.append(Path(rel).name)
        print(("✅ REVERTED: " + ", ".join(done)) if done else "❌ ABORT (nothing written): no .bak found")
        return

    file_src, err = build()
    if err:
        print("❌ ABORT (nothing written): " + err)
        return

    if mode == "--dry-run":
        print("🔍 2 anchors matched 1x | index.css (.ap-msg-bubble -> inherit), AutopilotPanel.tsx (default 10)")
        print("🔍 ✅ DRY RUN OK")
        return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    for rel in file_src:
        shutil.copy2(ROOT / rel, BAK_DIR / (Path(rel).name + ".pre101_fontsync.bak"))
        (ROOT / rel).write_text(file_src[rel], encoding="utf-8")
    print("✅ APPLIED: bubbles now inherit the Chat Font slider (match compaction); default 10 (%d files)" % len(file_src))

if __name__ == "__main__":
    main()
