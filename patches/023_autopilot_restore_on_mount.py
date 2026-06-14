#!/usr/bin/env python3
"""Patch 023: AutopilotPanel fetches /api/autopilot/history on mount -> chat survives refresh."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TGT  = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
BAK  = ROOT / "docs" / ".bak" / "AutopilotPanel.tsx.pre023.bak"
CHK="\u2713"; DRY="--dry-run" in sys.argv; REV="--revert" in sys.argv
def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)
if REV:
    if not BAK.exists(): abort("no .bak at %s" % BAK)
    TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
    print("REVERTED - AutopilotPanel.tsx from %s" % BAK.name); sys.exit(0)
src = TGT.read_text(encoding="utf-8")
if "patch023: restore durable conversation" in src: abort("already applied")
anchor = "  useEffect(() => { loadSessionList(); }, [loadSessionList]);\n"
add = (anchor +
"\n"
"  // patch023: restore durable conversation on mount (survives browser refresh)\n"
"  useEffect(() => {\n"
"    fetch(`${AP_BASE}/history`)\n"
"      .then(r => r.json())\n"
"      .then(d => {\n"
"        const hist: Message[] = [];\n"
"        let i = 0;\n"
"        for (const m of (d.history ?? [])) {\n"
"          if ((m.role === \"user\" || m.role === \"assistant\") && (m.content ?? \"\").trim()) {\n"
"            hist.push({ id: `hist-${i++}`, role: m.role, content: m.content });\n"
"          }\n"
"        }\n"
"        if (hist.length) setMessages(hist);\n"
"      })\n"
"      .catch(() => {});\n"
"  }, []);\n")
n = src.count(anchor)
if n != 1: abort("anchor x%d (want 1)" % n)
src = src.replace(anchor, add, 1)
if DRY:
    print("would insert mount /history fetch after loadSessionList effect")
    print(CHK + " DRY RUN OK"); sys.exit(0)
BAK.parent.mkdir(parents=True, exist_ok=True)
BAK.write_text(TGT.read_text(encoding="utf-8"), encoding="utf-8")
TGT.write_text(src, encoding="utf-8")
print("APPLIED - AutopilotPanel.tsx: +mount /history restore (.bak -> %s)" % BAK.name)
