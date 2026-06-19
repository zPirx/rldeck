#!/usr/bin/env python3
"""115: header shows current session name; click -> inline input -> POST /session/save (re-keys) -> reload."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "AutopilotPanel.tsx.pre115.bak"

E1_OLD = '  const [showSessions,  setShowSessions]  = useState(false);'
E1_NEW = '''  const [showSessions,  setShowSessions]  = useState(false);
  const [curSession,    setCurSession]    = useState("default");
  const [renaming,      setRenaming]      = useState(false);
  const [renameVal,     setRenameVal]     = useState("");'''

E2_OLD = '    setSessions(d.sessions ?? []);'
E2_NEW = '''    setSessions(d.sessions ?? []);
    if (d.current) setCurSession(d.current);'''

E3_OLD = '  useEffect(() => { loadSessionList(); }, [loadSessionList]);'
E3_NEW = '''  useEffect(() => { loadSessionList(); }, [loadSessionList]);

  const commitRename = useCallback(async () => {
    const name = renameVal.trim();
    setRenaming(false);
    if (!name || name === curSession) return;
    await fetch(`${AP_BASE}/session/save`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    }).catch(() => {});
    setCurSession(name);
    loadSessionList();
  }, [renameVal, curSession, loadSessionList]);'''

E4_OLD = '''        <div style={{ flex: 1 }} />
        <Tooltip text={copyTooltip} position="top" align="right">'''
E4_NEW = '''        <div style={{ flex: 1 }} />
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

EDITS = [(E1_OLD, E1_NEW), (E2_OLD, E2_NEW), (E3_OLD, E3_NEW), (E4_OLD, E4_NEW)]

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
        print("\U0001f50d DRY RUN OK: 4/4 anchors x1; session-name header + rename (+%d lines). TS via Vite." % delta); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED AutopilotPanel.tsx: session-name header + rename | .bak docs/.bak/%s | net %+d lines" % (BAK.name, delta))

if __name__ == "__main__":
    main()
