#!/usr/bin/env python3
"""139: move the autopilot log-strip rows/font controls from the LLM panel into the chat settings panel; same usePersistentState keys so the strip stays driven."""
import sys, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AP = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
LS = ROOT / "frontend" / "src" / "components" / "LLMServerTab.tsx"
BAK_DIR = ROOT / "docs" / ".bak"
BAK_AP = BAK_DIR / "AutopilotPanel.tsx.pre139.bak"
BAK_LS = BAK_DIR / "LLMServerTab.tsx.pre139.bak"
CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(m):
    print(f"{CROSS} ABORT (nothing written): {m}")
    sys.exit(1)

if REV:
    n = 0
    for bak, tgt in ((BAK_AP, AP), (BAK_LS, LS)):
        if bak.exists():
            shutil.copy2(bak, tgt); n += 1
    print(f"{CHECK} REVERTED {n} file(s)" if n else f"{CROSS} no .bak to revert")
    sys.exit(0 if n else 1)

ap = AP.read_text(encoding="utf-8")
ls = LS.read_text(encoding="utf-8")

if "rldeck_serverlog_rows" in ap or "Log Rows" in ap:
    abort("AutopilotPanel already has the log controls")

A1 = '  const [open, setOpen] = usePersistentState("rldeck_ap_settings_open", true);'
if ap.count(A1) != 1:
    abort(f"AP hook anchor {ap.count(A1)}x != 1")
N1 = A1 + ('\n  const [logRows, setLogRows] = usePersistentState("rldeck_serverlog_rows", 8);  // 139: moved from LLMServerTab'
           '\n  const [logFont, setLogFont] = usePersistentState("rldeck_serverlog_font", 9);')

A2 = '          <span className="ap-inference-val">{opts.chat_font_size}</span>\n        </div>'
if ap.count(A2) != 1:
    abort(f"AP chat-font anchor {ap.count(A2)}x != 1 (run cat -A)")
ROWS = '''

        {/* Log strip - moved from LLM panel (patch 139) */}
        <div className="ap-inference-row">
          <span className="ap-inference-label">Log Rows</span>
          <input type="range" min={3} max={40} step={1}
            value={logRows}
            className="ap-inference-slider"
            onChange={e => setLogRows(parseInt(e.target.value))}
          />
          <span className="ap-inference-val">{logRows}</span>
        </div>

        <div className="ap-inference-row">
          <span className="ap-inference-label">Log Font</span>
          <input type="range" min={7} max={16} step={1}
            value={logFont}
            className="ap-inference-slider"
            onChange={e => setLogFont(parseInt(e.target.value))}
          />
          <span className="ap-inference-val">{logFont}</span>
        </div>'''
N2 = A2 + ROWS

ap2 = ap.replace(A1, N1, 1).replace(A2, N2, 1)

block_re = re.compile(
    r'[ \t]*<div style=\{\{ display: "flex", alignItems: "center", gap: 10,.*?'
    r'<NumSpin value=\{apLogFont\}[^/]*/></label>\s*</div>\n',
    re.DOTALL)
hits = block_re.findall(ls)
if len(hits) != 1:
    abort(f"LS control block matched {len(hits)}x != 1 (run cat -A)")
ls2 = block_re.sub('      {/* serverlog rows/font controls moved to chat settings - patch 139 */}\n', ls, count=1)

if "Log Rows" not in ap2 or "Log Font" not in ap2:
    abort("AP rows not inserted")
if "Autopilot log strip:" in ls2:
    abort("LS block not removed")

if DRY:
    print(f"{GLASS} DRY RUN OK - AP +2 hooks +2 control rows; LS -1 control block; all anchors 1x")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(AP, BAK_AP); shutil.copy2(LS, BAK_LS)
AP.write_text(ap2, encoding="utf-8")
LS.write_text(ls2, encoding="utf-8")
print(f"{CHECK} APPLIED: AutopilotPanel +Log Rows/Log Font; LLMServerTab -log-strip controls (.bak x2)")
