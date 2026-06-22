#!/usr/bin/env python3
"""162: evicted tool frame dimmed+tagged+wider; evicted agent bubble stays identifiable; stub [evicted]; kebab header 'seq N | X tok'."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
SC = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK_S = ROOT / "docs/.bak/store_compaction.py.pre162.bak"
BAK_P = ROOT / "docs/.bak/AutopilotPanel.tsx.pre162.bak"

# backend: stub -> [evicted] (always override evicted display, ignore stale stored stub)
STUB_OLD = '''            _kind = "tool" if role == "tool_result" else role
            if in_ctx == 2 and not pinned:
                content = stub or f"[evicted: seq {seq} - {_kind}]"'''
STUB_NEW = '''            _kind = "tool" if role == "tool_result" else role
            if in_ctx == 2 and not pinned:
                content = f"[evicted: seq {seq} - {_kind}]"'''

# frontend: kebab header one row, pipe separator
HDR_OLD = '            seq {msg.seq ?? "?"} . {msg.tokenCount ?? 0} tok'
HDR_NEW = '            seq {msg.seq ?? "?"} | {msg.tokenCount ?? 0} tok'

# tool bubble: widen + pass evicted into ToolFrame + dim wrapper when evicted
TOOL_OLD = '''      <div ref={toolRef} className="ap-msg ap-msg--tool"
           style={{ position: "relative", paddingRight: 22, maxWidth: "85%",
                    zIndex: menuOpen ? 30 : "auto" }}>
        {kebab}
        <ToolFrame frame={msg.toolCall} onToggle={() => onToolToggle?.(msg.id)} />
      </div>'''
TOOL_NEW = '''      <div ref={toolRef} className="ap-msg ap-msg--tool"
           style={{ position: "relative", paddingRight: 22, maxWidth: "97%",
                    zIndex: menuOpen ? 30 : "auto",
                    opacity: msg.state === "evicted" ? 0.5 : 1 }}>
        {kebab}
        <ToolFrame frame={msg.toolCall} evicted={msg.state === "evicted"} onToggle={() => onToolToggle?.(msg.id)} />
      </div>'''

# ToolFrame: accept evicted prop + tag in header
TF_SIG_OLD = 'function ToolFrame({ frame, onToggle }: { frame: ToolCallFrame; onToggle: () => void }) {'
TF_SIG_NEW = 'function ToolFrame({ frame, onToggle, evicted }: { frame: ToolCallFrame; onToggle: () => void; evicted?: boolean }) {'

TF_HDR_OLD = '        <span className="ap-tool-name">{frame.name}</span>'
TF_HDR_NEW = '''        <span className="ap-tool-name">{frame.name}</span>
        {evicted && <span style={{ fontSize: 8, color: "var(--text3)", border: "1px solid var(--text3)",
                                   borderRadius: 3, padding: "0 4px", marginLeft: 4, letterSpacing: 0.5 }}>EVICTED</span>}'''

# agent evicted chat bubble: keep identifiable - prefix the displayContent default render is via displayContent.
# Tag evicted assistant/user bubbles in the default return wrapper (add a small badge). Anchor the default div.
DEF_OLD = '    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative", paddingRight: 22, zIndex: menuOpen ? 30 : "auto" }}>'
DEF_NEW = '''    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")} style={{ position: "relative", paddingRight: 22, zIndex: menuOpen ? 30 : "auto", opacity: msg.state === "evicted" ? 0.5 : 1 }}>
      {msg.state === "evicted" && <span style={{ fontSize: 8, color: "var(--text3)", border: "1px solid var(--text3)", borderRadius: 3, padding: "0 4px", marginRight: 4, letterSpacing: 0.5 }}>EVICTED</span>}'''

def main():
    if REV:
        ok = True
        for bak, tgt in ((BAK_S, SC), (BAK_P, PANEL)):
            if bak.exists(): tgt.write_text(bak.read_text())
            else: ok = False
        print("REVERTED" if ok else "ABORT (nothing written): a .bak missing"); return

    ssrc = SC.read_text(); psrc = PANEL.read_text()
    checks = [("stub", ssrc, STUB_OLD), ("hdr", psrc, HDR_OLD), ("tool", psrc, TOOL_OLD),
              ("tf-sig", psrc, TF_SIG_OLD), ("tf-hdr", psrc, TF_HDR_OLD), ("def", psrc, DEF_OLD)]
    for label, src, a in checks:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return

    sout = ssrc.replace(STUB_OLD, STUB_NEW)
    pout = (psrc.replace(HDR_OLD, HDR_NEW).replace(TOOL_OLD, TOOL_NEW)
                .replace(TF_SIG_OLD, TF_SIG_NEW).replace(TF_HDR_OLD, TF_HDR_NEW).replace(DEF_OLD, DEF_NEW))

    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 6 anchors 1x; evicted tool dim+EVICTED tag+wider, evicted chat bubble tagged, stub [evicted], header 'seq N | X tok'")
        return
    BAK_S.parent.mkdir(parents=True, exist_ok=True)
    BAK_S.write_text(ssrc); SC.write_text(sout)
    BAK_P.write_text(psrc); PANEL.write_text(pout)
    print("APPLIED OK: evicted design (tool+chat) + label + header")

main()
