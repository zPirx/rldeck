#!/usr/bin/env python3
"""163: EVICTED tag inside bubble (user+assistant); fix menu transparency on evicted (kebab outside the dimmed wrapper opacity); drop doubled seq; evicted line -> menu top."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre163.bak"

# 1) move EVICTED out of the wrapper-first-child into the bubble; remove wrapper opacity so kebab stays opaque.
#    Dim only the bubble content, not the kebab.
DEF_OLD = '''    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative", paddingRight: 22, zIndex: menuOpen ? 30 : "auto", opacity: msg.state === "evicted" ? 0.5 : 1 }}>
      {msg.state === "evicted" && <span style={{ fontSize: 8, color: "var(--text3)", border: "1px solid var(--text3)", borderRadius: 3, padding: "0 4px", marginRight: 4, letterSpacing: 0.5 }}>EVICTED</span>}
      {kebab}'''
DEF_NEW = '''    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative", paddingRight: 22, zIndex: menuOpen ? 30 : "auto" }}>
      {kebab}'''

# inside the bubble div: add EVICTED tag as first child + dim the bubble (not the kebab)
BUB_OLD = '      <div className={cn("ap-msg-bubble", isUser && "ap-msg-bubble--user")}>'
BUB_NEW = '''      <div className={cn("ap-msg-bubble", isUser && "ap-msg-bubble--user")} style={{ opacity: msg.state === "evicted" ? 0.5 : 1 }}>
        {msg.state === "evicted" && <span style={{ fontSize: 8, color: "var(--text3)", border: "1px solid var(--text3)", borderRadius: 3, padding: "0 4px", marginRight: 4, letterSpacing: 0.5 }}>EVICTED</span>}'''

# 2) tool frame: same - opacity off the wrapper (kebab opaque), dim only the frame
TOOL_OLD = '''           style={{ position: "relative", paddingRight: 22, maxWidth: "97%",
                    zIndex: menuOpen ? 30 : "auto",
                    opacity: msg.state === "evicted" ? 0.5 : 1 }}>
        {kebab}
        <ToolFrame frame={msg.toolCall} evicted={msg.state === "evicted"} onToggle={() => onToolToggle?.(msg.id)} />'''
TOOL_NEW = '''           style={{ position: "relative", paddingRight: 22, maxWidth: "97%",
                    zIndex: menuOpen ? 30 : "auto" }}>
        {kebab}
        <div style={{ opacity: msg.state === "evicted" ? 0.5 : 1 }}>
          <ToolFrame frame={msg.toolCall} evicted={msg.state === "evicted"} onToggle={() => onToolToggle?.(msg.id)} />
        </div>'''

# 3+4) menu: drop the doubled seq footer; put the evicted line at the TOP (under the seq|tok header)
HDR_OLD = '''          <div style={{ padding: "4px 10px", fontSize: 9, color: "var(--text3)",
                        borderBottom: "1px solid #3a3f4b", fontFamily: "var(--font-mono)" }}>
            seq {msg.seq ?? "?"} | {msg.tokenCount ?? 0} tok
          </div>'''
HDR_NEW = '''          <div style={{ padding: "4px 10px", fontSize: 9, color: "var(--text3)",
                        borderBottom: "1px solid #3a3f4b", fontFamily: "var(--font-mono)" }}>
            seq {msg.seq ?? "?"} | {msg.tokenCount ?? 0} tok
            {msg.state === "evicted" && <span style={{ marginLeft: 6, color: "var(--accent)" }}>[evicted]</span>}
          </div>'''

# remove the old evicted footer in the menu
FOOT_OLD = '''          {msg.state === "evicted" && (
            <div style={{ padding: "4px 10px", fontSize: 9, color: "var(--text3)", borderTop: "1px solid var(--border)" }}>
              {(msg.content ?? "").slice(0, 60) || "[evicted]"}
            </div>
          )}'''
FOOT_NEW = ''

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        PANEL.write_text(BAK.read_text()); print("REVERTED"); return

    src = PANEL.read_text()
    checks = [("def", DEF_OLD), ("bub", BUB_OLD), ("tool", TOOL_OLD), ("hdr", HDR_OLD), ("foot", FOOT_OLD)]
    for label, a in checks:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return
    out = (src.replace(DEF_OLD, DEF_NEW).replace(BUB_OLD, BUB_NEW).replace(TOOL_OLD, TOOL_NEW)
              .replace(HDR_OLD, HDR_NEW).replace(FOOT_OLD, FOOT_NEW))
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 5 anchors 1x; EVICTED inside bubble (both roles), kebab opaque, seq de-doubled, [evicted] at menu top")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); PANEL.write_text(out)
    print("APPLIED OK: evicted tag inside bubble + opaque menu + single seq + evicted at menu top")

main()
