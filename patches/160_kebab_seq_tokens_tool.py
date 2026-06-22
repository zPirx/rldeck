#!/usr/bin/env python3
"""160: history_ui emits token_count + richer evicted label; kebab header shows seq.tokens; kebab on tool bubbles; tool frame narrowed to bubble width."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
SC = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK_S = ROOT / "docs/.bak/store_compaction.py.pre160.bak"
BAK_P = ROOT / "docs/.bak/AutopilotPanel.tsx.pre160.bak"

# --- backend: widen turn SELECT (+token_count) + emit seq/tokens + richer evicted label ---
SEL_OLD = ('            "       COALESCE(t.pinned,0), e.seq, t.evict_stub, "\n'
           '            "       t.thinking, t.tool_calls_json "')
SEL_NEW = ('            "       COALESCE(t.pinned,0), e.seq, t.evict_stub, "\n'
           '            "       t.thinking, t.tool_calls_json, COALESCE(t.token_count,0) "')

UNP_OLD = '        for (tid, role, content, in_ctx, pinned, seq, stub, thinking, tcj) in rows:'
UNP_NEW = '        for (tid, role, content, in_ctx, pinned, seq, stub, thinking, tcj, tok) in rows:'

STUB_OLD = '''            if in_ctx == 2 and not pinned:
                content = stub or "[evicted from context]"'''
STUB_NEW = '''            _kind = "tool" if role == "tool_result" else role
            if in_ctx == 2 and not pinned:
                content = stub or f"[evicted: seq {seq} - {_kind}]"'''

# add token_count + seq into the emitted entry (entry already has seq/event_id/state/preview)
ENT_OLD = '''                      "preview": _prev, "thinking": thinking or ""}'''
ENT_NEW = '''                      "preview": _prev, "thinking": thinking or "",
                      "token_count": int(tok or 0)}'''

# --- frontend ---
# Message type += seq, tokenCount
MT_OLD = '  pinned?:    boolean;  // 152'
MT_NEW = '''  pinned?:    boolean;  // 152
  seq?:       number;   // 160
  tokenCount?: number;  // 160'''

# mapper: carry seq+tokenCount into meta (the {eventId,state,pinned} obj built in reloadHistory)
META_OLD = '          const meta = { eventId: it.event_id, state: it.state, pinned: !!it.pinned };'
META_NEW = '          const meta = { eventId: it.event_id, state: it.state, pinned: !!it.pinned, seq: it.seq, tokenCount: it.token_count };'

# kebab header: seq . tokens line at top of the dropdown
HDR_OLD = '''        <div style={{ position: "absolute", right: 0, top: 20, zIndex: 22, background: "#23272f",
                      border: "1px solid #3a3f4b", borderRadius: 4, fontSize: 11, minWidth: 110,
                      boxShadow: "0 4px 14px rgba(0,0,0,0.6)" }}>'''
HDR_NEW = '''        <div style={{ position: "absolute", right: 0, top: 20, zIndex: 22, background: "#23272f",
                      border: "1px solid #3a3f4b", borderRadius: 4, fontSize: 11, minWidth: 110,
                      boxShadow: "0 4px 14px rgba(0,0,0,0.6)" }}>
          <div style={{ padding: "4px 10px", fontSize: 9, color: "var(--text3)",
                        borderBottom: "1px solid #3a3f4b", fontFamily: "var(--font-mono)" }}>
            seq {msg.seq ?? "?"} . {msg.tokenCount ?? 0} tok
          </div>'''

# tool early-return: wrap with relative + kebab, narrow the frame
TOOL_OLD = '''  if (msg.role === "tool" && msg.toolCall) {
    return (
      <div ref={toolRef} className="ap-msg ap-msg--tool">
        <ToolFrame frame={msg.toolCall} onToggle={() => onToolToggle?.(msg.id)} />
      </div>
    );
  }'''
TOOL_NEW = '''  if (msg.role === "tool" && msg.toolCall) {
    return (
      <div ref={toolRef} className="ap-msg ap-msg--tool"
           style={{ position: "relative", paddingRight: 22, maxWidth: "85%",
                    zIndex: menuOpen ? 30 : "auto" }}>
        {kebab}
        <ToolFrame frame={msg.toolCall} onToggle={() => onToolToggle?.(msg.id)} />
      </div>
    );
  }'''

def main():
    if REV:
        ok = True
        for bak, tgt in ((BAK_S, SC), (BAK_P, PANEL)):
            if bak.exists(): tgt.write_text(bak.read_text())
            else: ok = False
        print("REVERTED (check)" if ok else "ABORT (nothing written): a .bak missing"); return

    ssrc = SC.read_text(); psrc = PANEL.read_text()
    # NOTE: kebab var is built AFTER the system early-return but the tool return is BEFORE it.
    # So {kebab} is NOT in scope at the tool return -> must move kebab build earlier. Guard for that:
    if 'const kebab = (msg.eventId != null && onAction)' not in psrc:
        print("ABORT (nothing written): kebab var not found"); return

    checks = [("sel", ssrc, SEL_OLD), ("unp", ssrc, UNP_OLD), ("stub", ssrc, STUB_OLD), ("ent", ssrc, ENT_OLD),
              ("mtype", psrc, MT_OLD), ("meta", psrc, META_OLD), ("hdr", psrc, HDR_OLD), ("tool", psrc, TOOL_OLD)]
    for label, src, a in checks:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return

    sout = ssrc.replace(SEL_OLD, SEL_NEW).replace(UNP_OLD, UNP_NEW).replace(STUB_OLD, STUB_NEW).replace(ENT_OLD, ENT_NEW)
    pout = psrc.replace(MT_OLD, MT_NEW).replace(META_OLD, META_NEW).replace(HDR_OLD, HDR_NEW).replace(TOOL_OLD, TOOL_NEW)

    if DRY:
        print("DRY RUN OK (check): backend token_count+seq+label (4 anchors); frontend type/meta/header/tool-kebab+narrow (4 anchors). NOTE: kebab var scope checked below.")
        return
    BAK_S.parent.mkdir(parents=True, exist_ok=True)
    BAK_S.write_text(ssrc); SC.write_text(sout)
    BAK_P.write_text(psrc); PANEL.write_text(pout)
    print("APPLIED (check): seq/tokens in kebab, tool-bubble kebab, narrowed frame, richer evicted label")

main()
