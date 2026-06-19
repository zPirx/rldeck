#!/usr/bin/env python3
"""104: move Input Rows out of the inference slider array into a UI group (relabel only; same opts blob)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "AutopilotPanel.tsx.pre104.bak"

OLD_ARRAY_ROW = '          { label: "Input Rows",  key: "input_rows"  as const, min: 1,   max: 15,    step: 1    },\n'
NEW_ARRAY_ROW = ''

OLD_CHATFONT = """        ))}

        <div className="ap-inference-row">
          <span className="ap-inference-label">Chat Font</span>"""

NEW_CHATFONT = """        ))}

        {/* UI */}
        <div className="ap-inference-row">
          <span className="ap-inference-label">Input Rows</span>
          <input type="range" min={1} max={15} step={1}
            value={opts.input_rows}
            className="ap-inference-slider"
            onChange={e => onChange({ input_rows: parseInt(e.target.value) })}
          />
          <span className="ap-inference-val">{opts.input_rows}</span>
        </div>

        <div className="ap-inference-row">
          <span className="ap-inference-label">Chat Font</span>"""

EDITS = [(OLD_ARRAY_ROW, NEW_ARRAY_ROW), (OLD_CHATFONT, NEW_CHATFONT)]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED AutopilotPanel.tsx from %s" % BAK.name); return

    src = TGT.read_text(encoding="utf-8")
    out = src
    for i, (old, new) in enumerate(EDITS, 1):
        n = out.count(old)
        if n != 1:
            print("\u274c ABORT (nothing written): edit %d anchor count=%d (expected 1)" % (i, n)); return
        out = out.replace(old, new, 1)

    delta = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 2/2 anchors x1; Input Rows -> UI group (+%d lines, same opts)" % delta); return

    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED AutopilotPanel.tsx: 2 edits | .bak docs/.bak/%s | net %+d lines" % (BAK.name, delta))

if __name__ == "__main__":
    main()
