#!/usr/bin/env python3
"""120: header shows configurable agent_name (default Alice); fix name-button overlap (auto size); add 'Agent Name' under Identity."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AP = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
ST = ROOT / "frontend" / "src" / "components" / "SettingsTab.tsx"
BAKDIR = ROOT / "docs" / ".bak"

AP1_OLD = '  const [curSession,    setCurSession]    = useState("default");'
AP1_NEW = ('  const [curSession,    setCurSession]    = useState("default");\n'
           '  const [agentName] = usePersistentState("agent_name", "Alice");')

AP2_OLD = '          <span>Autopilot</span>'
AP2_NEW = '          <span>{agentName}</span>'

AP3_OLD = '              <button className="ap-session-btn" style={{ padding: "0 4px" }}'
AP3_NEW = '              <button className="ap-session-btn" style={{ padding: "0 4px", width: "auto", height: "auto" }}'

ST_OLD = '''              onChange={e => set({ user_id: e.target.value })}
              placeholder="user1"
            />
          </Row>'''
ST_NEW = '''              onChange={e => set({ user_id: e.target.value })}
              placeholder="user1"
            />
          </Row>
          <Row label="Agent Name" hint="The name your autopilot goes by - shown in the chat header, and the agent refers to itself by it. Internally it's still 'autopilot'." search={q}>
            <input
              className="st-input"
              value={s.agent_name ?? "Alice"}
              onChange={e => set({ agent_name: e.target.value })}
              placeholder="Alice"
            />
          </Row>'''

PLAN = [
    (AP, [(AP1_OLD, AP1_NEW), (AP2_OLD, AP2_NEW), (AP3_OLD, AP3_NEW)], "AutopilotPanel.tsx.pre120.bak"),
    (ST, [(ST_OLD, ST_NEW)], "SettingsTab.tsx.pre120.bak"),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        ok = True
        for tgt, _, bname in PLAN:
            bak = BAKDIR / bname
            if bak.exists(): tgt.write_text(bak.read_text(encoding="utf-8"), encoding="utf-8")
            else: ok = False; print("\u274c missing .bak %s" % bak)
        if ok: print("\u2705 REVERTED AutopilotPanel + SettingsTab")
        return
    staged = []
    for tgt, edits, bname in PLAN:
        src = tgt.read_text(encoding="utf-8"); out = src
        for i, (old, new) in enumerate(edits, 1):
            n = out.count(old)
            if n != 1:
                print("\u274c ABORT (nothing written): %s edit %d count=%d (expected 1)" % (tgt.name, i, n)); return
            out = out.replace(old, new, 1)
        staged.append((tgt, src, out, bname))
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: AutopilotPanel 3/3 + SettingsTab 1/1; header agent_name + overlap fix + Identity field"); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    for tgt, src, out, bname in staged:
        (BAKDIR / bname).write_text(src, encoding="utf-8")
        tgt.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED: header shows agent_name + auto-width name + Agent Name setting | 2 .baks in docs/.bak/")

if __name__ == "__main__":
    main()
