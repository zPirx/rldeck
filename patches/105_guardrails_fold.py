#!/usr/bin/env python3
"""105: wrap the guardrails block in a collapsed <details> container (label -> summary). No state change."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "AutopilotPanel.tsx.pre105.bak"

OLD_OPEN = """        <div style={{ padding: "8px 8px 4px", fontSize: 9, color: "var(--text3)", textTransform: "uppercase",
            letterSpacing: "0.07em", borderTop: "1px solid var(--border)", marginTop: 6 }}>
          \U0001f6e1 Guardrails
        </div>"""

NEW_OPEN = """        <details style={{ borderTop: "1px solid var(--border)", marginTop: 6 }}>
          <summary style={{ padding: "8px 8px 4px", fontSize: 9, color: "var(--text3)", textTransform: "uppercase",
              letterSpacing: "0.07em", cursor: "pointer", listStyle: "revert" }}>
            \U0001f6e1 Guardrails
          </summary>"""

OLD_CLOSE = """              <span className="ap-inference-val">{val}</span>
            </div>
          );
        })}

      </div>
    </div>
  );"""

NEW_CLOSE = """              <span className="ap-inference-val">{val}</span>
            </div>
          );
        })}
        </details>

      </div>
    </div>
  );"""

EDITS = [(OLD_OPEN, NEW_OPEN), (OLD_CLOSE, NEW_CLOSE)]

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
            print("\u274c ABORT (nothing written): edit %d anchor count=%d (expected 1) -- cat -A the region" % (i, n)); return
        out = out.replace(old, new, 1)

    delta = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 2/2 anchors x1; guardrails -> collapsed <details> (+%d lines)" % delta); return

    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED AutopilotPanel.tsx: 2 edits | .bak docs/.bak/%s | net %+d lines" % (BAK.name, delta))

if __name__ == "__main__":
    main()
