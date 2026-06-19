#!/usr/bin/env python3
"""patch 100: add a Chat Font control (chat_font_size) that scales bubbles + compaction via .ap-conversation fontSize. Persists in the rldeck_ap_inference blob (server-backed)."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK_DIR = ROOT / "docs/.bak"
REL = "frontend/src/components/workshop/AutopilotPanel.tsx"

EDITS = [
('''  compact_threshold: number;
}''',
'''  compact_threshold: number;
  chat_font_size: number;
}'''),

('''  compact_threshold: 24000,
};''',
'''  compact_threshold: 24000,
  chat_font_size: 12,
};'''),

('''className="ap-conversation" ref={convRef} onScroll={''',
'''className="ap-conversation" ref={convRef} style={{ fontSize: inferenceOpts.chat_font_size }} onScroll={'''),

('''        {/* Thinking mode */}''',
'''        <div className="ap-inference-row">
          <span className="ap-inference-label">Chat Font</span>
          <input type="range" min={9} max={20} step={1}
            value={opts.chat_font_size}
            className="ap-inference-slider"
            onChange={e => onChange({ chat_font_size: parseInt(e.target.value) })}
          />
          <span className="ap-inference-val">{opts.chat_font_size}</span>
        </div>

        {/* Thinking mode */}'''),
]

def build():
    cur = (ROOT / REL).read_text(encoding="utf-8")
    for old, new in EDITS:
        if old not in cur:
            return None, "anchor not found (already patched or drift): %r" % old[:46]
        if cur.count(old) != 1:
            return None, "anchor matched %d times (expected 1): %r" % (cur.count(old), old[:46])
        cur = cur.replace(old, new, 1)
    return cur, None

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    bak = BAK_DIR / (Path(REL).name + ".pre100_chatfont.bak")

    if mode == "--revert":
        if bak.exists():
            shutil.copy2(bak, ROOT / REL); print("✅ REVERTED %s" % Path(REL).name)
        else:
            print("❌ ABORT (nothing written): no .bak at %s" % bak)
        return

    new_src, err = build()
    if err:
        print("❌ ABORT (nothing written): " + err)
        return

    if mode == "--dry-run":
        print("🔍 4 anchors matched 1x (InferenceOpts field, default, .ap-conversation style, Chat Font control)")
        print("🔍 ✅ DRY RUN OK")
        return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / REL, bak)
    (ROOT / REL).write_text(new_src, encoding="utf-8")
    print("✅ APPLIED %s: Chat Font control added, scales bubbles + compaction; .bak -> %s" % (Path(REL).name, bak.name))

if __name__ == "__main__":
    main()
