#!/usr/bin/env python3
"""171: evicted bubble renders kind as plain text (skip thinking/markdown branches that add an empty block row)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre171.bak"

OLD = '''        {msg.state === "evicted" && <span style={{ fontSize: 8, color: "var(--text3)", border: "1px solid var(--text3)", borderRadius: 3, padding: "0 4px", letterSpacing: 0.5, flex: "0 0 auto" }}>EVICTED</span>}
        {thinkingText && ('''
NEW = '''        {msg.state === "evicted" && <span style={{ fontSize: 8, color: "var(--text3)", border: "1px solid var(--text3)", borderRadius: 3, padding: "0 4px", letterSpacing: 0.5, flex: "0 0 auto" }}>EVICTED</span>}
        {msg.state === "evicted" ? (
          <span style={{ color: "var(--text3)" }}>{displayContent}</span>
        ) : (<>
        {thinkingText && ('''

# close the fragment after the content ternary block. Anchor on the bubble div close.
CLOSE_OLD = '''            ? <div className="ap-markdown" dangerouslySetInnerHTML={renderedContent} />
            : displayContent
        }
      </div>'''
CLOSE_NEW = '''            ? <div className="ap-markdown" dangerouslySetInnerHTML={renderedContent} />
            : displayContent
        }
        </>)}
      </div>'''

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        PANEL.write_text(BAK.read_text()); print("REVERTED"); return
    src = PANEL.read_text()
    for label, a in [("open", OLD), ("close", CLOSE_OLD)]:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return
    out = src.replace(OLD, NEW).replace(CLOSE_OLD, CLOSE_NEW)
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 2 anchors 1x; evicted -> plain kind text, non-evicted unchanged in fragment")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); PANEL.write_text(out)
    print("APPLIED OK: evicted bubble plain text, empty row gone")

main()
