#!/usr/bin/env python3
"""118: move click-to-rename session element from the gauge bar into the AUTOPILOT header (beside the title)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "AutopilotPanel.tsx.pre118.bak"

# 1: insert the rename element into the header title (after the Autopilot span)
H_OLD = '''          <Zap size={12} className={cn("autopilot-icon", enabled && "autopilot-icon--active")} />
          <span>Autopilot</span>
        </div>'''
H_NEW = '''          <Zap size={12} className={cn("autopilot-icon", enabled && "autopilot-icon--active")} />
          <span>Autopilot</span>
          <span style={{ opacity: 0.4, margin: "0 3px" }}>/</span>
          {renaming ? (
            <input className="ap-session-btn" autoFocus value={renameVal}
              style={{ fontSize: 11, maxWidth: 160 }}
              onChange={e => setRenameVal(e.target.value)}
              onBlur={commitRename}
              onKeyDown={e => { if (e.key === "Enter") commitRename(); if (e.key === "Escape") setRenaming(false); }}
            />
          ) : (
            <Tooltip text="Click to rename session" position="top" align="left">
              <button className="ap-session-btn" style={{ maxWidth: 160, padding: "0 4px" }}
                onClick={() => { setRenameVal(curSession); setRenaming(true); }}>
                <span style={{ fontSize: 11, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{curSession}</span>
              </button>
            </Tooltip>
          )}
        </div>'''

# 2: remove the rename element from the gauge bar (keep the spacer + Copy)
B_OLD = '''        <div style={{ flex: 1 }} />
        {renaming ? (
          <input className="ap-session-btn" autoFocus value={renameVal}
            style={{ fontSize: 10, maxWidth: 140 }}
            onChange={e => setRenameVal(e.target.value)}
            onBlur={commitRename}
            onKeyDown={e => { if (e.key === "Enter") commitRename(); if (e.key === "Escape") setRenaming(false); }}
          />
        ) : (
          <Tooltip text="Click to rename session" position="top" align="right">
            <button className="ap-session-btn" style={{ maxWidth: 140 }}
              onClick={() => { setRenameVal(curSession); setRenaming(true); }}>
              <span style={{ fontSize: 10, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{curSession}</span>
            </button>
          </Tooltip>
        )}
        <Tooltip text={copyTooltip} position="top" align="right">'''
B_NEW = '''        <div style={{ flex: 1 }} />
        <Tooltip text={copyTooltip} position="top" align="right">'''

EDITS = [(H_OLD, H_NEW), (B_OLD, B_NEW)]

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
        print("\U0001f50d DRY RUN OK: 2/2 anchors x1; rename moved to header (+%d lines). TS via Vite." % delta); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED AutopilotPanel.tsx: rename moved into AUTOPILOT header | .bak docs/.bak/%s | net %+d lines" % (BAK.name, delta))

if __name__ == "__main__":
    main()
