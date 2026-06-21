#!/usr/bin/env python3
"""141: UI container gets a symbol; Guardrails -> same collapsible header (right chevron, no native left arrow, top separator, persisted open-state); UI rows compacted."""
import sys, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AP = ROOT / "frontend" / "src" / "components" / "workshop" / "AutopilotPanel.tsx"
CSS = ROOT / "frontend" / "src" / "index.css"
BAK_DIR = ROOT / "docs" / ".bak"
BAK_AP = BAK_DIR / "AutopilotPanel.tsx.pre141.bak"
BAK_CSS = BAK_DIR / "index.css.pre141.bak"
CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(m):
    print(f"{CROSS} ABORT (nothing written): {m}")
    sys.exit(1)

if REV:
    n = 0
    for bak, tgt in ((BAK_AP, AP), (BAK_CSS, CSS)):
        if bak.exists():
            shutil.copy2(bak, tgt); n += 1
    print(f"{CHECK} REVERTED {n} file(s)" if n else f"{CROSS} no .bak to revert")
    sys.exit(0 if n else 1)

ap = AP.read_text(encoding="utf-8")
css = CSS.read_text(encoding="utf-8")
if "rldeck_ap_guard_open" in ap:
    abort("already applied")

A1 = '  const [uiOpen, setUiOpen] = usePersistentState("rldeck_ap_ui_open", true);  // 140'
if ap.count(A1) != 1: abort(f"E1 anchor {ap.count(A1)}x")
ap = ap.replace(A1, A1 + '\n  const [guardOpen, setGuardOpen] = usePersistentState("rldeck_ap_guard_open", false);  // 141', 1)

A2 = "<span>UI</span>"
if ap.count(A2) != 1: abort(f"E2 anchor {ap.count(A2)}x")
ap = ap.replace(A2, "<span>\U0001F39B UI</span>", 1)

A3 = '{/* UI container (patch 140) - persisted open-state */}\n        <div style={{ borderTop: "1px solid var(--border)", marginTop: 6 }}>'
if ap.count(A3) != 1: abort(f"E3 anchor {ap.count(A3)}x (cat -A)")
ap = ap.replace(A3, '{/* UI container (patch 140) - persisted open-state */}\n        <div className="ap-ui-compact" style={{ borderTop: "1px solid var(--border)", marginTop: 6 }}>', 1)

guard = re.compile(
    r'<details style=\{\{ borderTop: "1px solid var\(--border\)", marginTop: 6 \}\}>(.*?)</details>',
    re.DOTALL)
hits = guard.findall(ap)
if len(hits) != 1: abort(f"E4 guardrails block {len(hits)}x (cat -A)")
m = guard.search(ap)
inner = m.group(1)
inner_no_summary = re.sub(r'^\s*<summary.*?</summary>', '', inner, count=1, flags=re.DOTALL)
if inner_no_summary == inner: abort("E4 summary not stripped")
new_block = (
    '<div style={{ borderTop: "1px solid var(--border)", marginTop: 6 }}>\n'
    '          <div onClick={() => setGuardOpen(!guardOpen)} style={{ padding: "8px 8px 4px", fontSize: 9, color: "var(--text3)", textTransform: "uppercase", letterSpacing: "0.07em", cursor: "pointer", display: "flex", alignItems: "center" }}>\n'
    '            <span>\U0001F6E1 Guardrails</span>\n'
    '            {guardOpen ? <ChevronDown size={11} style={{ marginLeft: "auto" }} /> : <ChevronUp size={11} style={{ marginLeft: "auto" }} />}\n'
    '          </div>\n'
    '          {guardOpen && (<>'
    + inner_no_summary +
    '</>)}\n        </div>'
)
ap = ap[:m.start()] + new_block + ap[m.end():]

A6 = ".ap-inference-row   { display: flex; align-items: center; gap: 6px; padding: 3px 8px; min-height: 22px; }"
if css.count(A6) != 1: abort(f"E6 css anchor {css.count(A6)}x (cat -A)")
css = css.replace(A6, A6 + "\n.ap-ui-compact .ap-inference-row { min-height: 18px; padding: 1px 8px; }", 1)

if "rldeck_ap_guard_open" not in ap: abort("guardOpen missing")
if guard.search(ap): abort("guardrails details not converted")
if "setGuardOpen(!guardOpen)" not in ap: abort("guardrails header not inserted")
if "ap-ui-compact" not in css: abort("compact css missing")

if DRY:
    print(f"{GLASS} DRY RUN OK - UI symbol; Guardrails -> controlled chevron header (no left arrow, top separator); UI rows compacted")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(AP, BAK_AP); shutil.copy2(CSS, BAK_CSS)
AP.write_text(ap, encoding="utf-8")
CSS.write_text(css, encoding="utf-8")
print(f"{CHECK} APPLIED: UI symbol + Guardrails matched to UI collapsible + compact UI rows (.bak x2)")
