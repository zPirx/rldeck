#!/usr/bin/env python3
"""140: group input-rows/chat-font/log-rows/log-font into one collapsible UI container below the clipboard toggles; persist open-state; cap Log Rows at 10."""
import sys, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AP = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
BAK_DIR = ROOT / "docs" / ".bak"
BAK = BAK_DIR / "AutopilotPanel.tsx.pre140.bak"
CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(m):
    print(f"{CROSS} ABORT (nothing written): {m}")
    sys.exit(1)

if REV:
    if not BAK.exists():
        abort("no .bak to revert")
    shutil.copy2(BAK, AP)
    print(f"{CHECK} REVERTED {AP.name} from {BAK.name}")
    sys.exit(0)

src = AP.read_text(encoding="utf-8")
if "rldeck_ap_ui_open" in src:
    abort("already applied (rldeck_ap_ui_open present)")

A1 = '  const [logFont, setLogFont] = usePersistentState("rldeck_serverlog_font", 9);'
if src.count(A1) != 1:
    abort(f"E1 hook anchor {src.count(A1)}x != 1")
src = src.replace(A1, A1 + '\n  const [uiOpen, setUiOpen] = usePersistentState("rldeck_ap_ui_open", true);  // 140', 1)

e2 = re.compile(
    r'        \{/\* UI \*/\}\n.*?'
    r'<span className="ap-inference-val">\{logFont\}</span>\n        </div>\n',
    re.DOTALL)
if len(e2.findall(src)) != 1:
    abort(f"E2 old-block matched {len(e2.findall(src))}x != 1 (run cat -A)")
src = e2.sub('', src, count=1)

A3 = ('              onClick={() => onChange({ include_thinking: !opts.include_thinking })}>\n'
      '              <span className="toggle-knob" />\n'
      '            </button>\n'
      '          </label>\n'
      '        </div>')
if src.count(A3) != 1:
    abort(f"E3 anchor {src.count(A3)}x != 1 (run cat -A)")

CONTAINER = '''

        {/* UI container (patch 140) - persisted open-state */}
        <div style={{ borderTop: "1px solid var(--border)", marginTop: 6 }}>
          <div onClick={() => setUiOpen(!uiOpen)} style={{ padding: "8px 8px 4px", fontSize: 9, color: "var(--text3)", textTransform: "uppercase", letterSpacing: "0.07em", cursor: "pointer", display: "flex", alignItems: "center" }}>
            <span>UI</span>
            {uiOpen ? <ChevronDown size={11} style={{ marginLeft: "auto" }} /> : <ChevronUp size={11} style={{ marginLeft: "auto" }} />}
          </div>
          {uiOpen && (<>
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
              <span className="ap-inference-label">Chat Font</span>
              <input type="range" min={9} max={20} step={1}
                value={opts.chat_font_size}
                className="ap-inference-slider"
                onChange={e => onChange({ chat_font_size: parseInt(e.target.value) })}
              />
              <span className="ap-inference-val">{opts.chat_font_size}</span>
            </div>
            <div className="ap-inference-row">
              <span className="ap-inference-label">Log Rows</span>
              <input type="range" min={3} max={10} step={1}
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
            </div>
          </>)}
        </div>'''

src = src.replace(A3, A3 + CONTAINER, 1)

if "rldeck_ap_ui_open" not in src:
    abort("uiOpen hook missing")
if "UI container (patch 140)" not in src:
    abort("container not inserted")
if "{/* UI */}" in src:
    abort("old inline UI block not removed")
if "max={10}" not in src:
    abort("Log Rows cap missing")

if DRY:
    print(f"{GLASS} DRY RUN OK - +uiOpen hook; old 4-row block removed; collapsible UI container after clipboard toggles; Log Rows max=10")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(AP, BAK)
AP.write_text(src, encoding="utf-8")
print(f"{CHECK} APPLIED {AP.name}: 4 controls -> one collapsible UI container below clipboard toggles; open-state persisted; Log Rows capped at 10 (.bak -> {BAK.name})")
