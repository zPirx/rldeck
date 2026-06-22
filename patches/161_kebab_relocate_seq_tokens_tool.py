#!/usr/bin/env python3
"""161: relocate kebab var above tool early-return (fixes 160 TDZ crash); + history_ui token_count/seq, kebab header seq.tokens, tool-bubble kebab, narrowed frame, richer evicted label."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
SC = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK_S = ROOT / "docs/.bak/store_compaction.py.pre161.bak"
BAK_P = ROOT / "docs/.bak/AutopilotPanel.tsx.pre161.bak"

KEBAB = '''  const kebab = (msg.eventId != null && onAction) ? (
    <span style={{ position: "absolute", top: 4, right: 6, zIndex: 21 }}>
      <button onMouseDown={(e) => e.stopPropagation()}
              onClick={(e) => { e.stopPropagation(); onMenuToggle?.(msg.id); }} title="turn actions"
              style={{ background: "none", border: "none", color: "var(--text2)", cursor: "pointer",
                       fontSize: 13, lineHeight: 1, padding: "0 2px", opacity: msg.pinned ? 1 : 0.75 }}>
        {msg.pinned ? "\\u2605" : "\\u22ee"}
      </button>
      {menuOpen && (
        <div style={{ position: "absolute", right: 0, top: 20, zIndex: 22, background: "#23272f",
                      border: "1px solid #3a3f4b", borderRadius: 4, fontSize: 11, minWidth: 110,
                      boxShadow: "0 4px 14px rgba(0,0,0,0.6)" }}>
          <div style={{ padding: "4px 10px", fontSize: 9, color: "var(--text3)",
                        borderBottom: "1px solid #3a3f4b", fontFamily: "var(--font-mono)" }}>
            seq {msg.seq ?? "?"} . {msg.tokenCount ?? 0} tok
          </div>
          {(msg.pinned ? [["unpin", "Unpin"]] : [["pin", "Pin"]])
            .concat(msg.state === "evicted" ? [["restore", "Restore"]] : [])
            .concat(msg.state === "live" && !msg.pinned ? [["evict", "Evict"]] : [])
            .map(([act, label]) => (
            <div key={act} onMouseDown={(e) => e.stopPropagation()}
                 onClick={(e) => { e.stopPropagation(); onAction(msg.eventId as number, act as any); onMenuToggle?.(msg.id); }}
                 style={{ padding: "5px 10px", cursor: "pointer", color: "var(--text)" }}
                 onMouseEnter={e => (e.currentTarget.style.background = "#313742")}
                 onMouseLeave={e => (e.currentTarget.style.background = "transparent")}>
              {label}
            </div>
          ))}
          {msg.state === "evicted" && (
            <div style={{ padding: "4px 10px", fontSize: 9, color: "var(--text3)", borderTop: "1px solid var(--border)" }}>
              {(msg.content ?? "").slice(0, 60) || "[evicted]"}
            </div>
          )}
        </div>
      )}
    </span>
  ) : null;'''

# OLD kebab (post-revert, no header line) to DELETE from after the system return
KEBAB_OLD = '''  const kebab = (msg.eventId != null && onAction) ? (
    <span style={{ position: "absolute", top: 4, right: 6, zIndex: 21 }}>
      <button onMouseDown={(e) => e.stopPropagation()}
              onClick={(e) => { e.stopPropagation(); onMenuToggle?.(msg.id); }} title="turn actions"
              style={{ background: "none", border: "none", color: "var(--text2)", cursor: "pointer",
                       fontSize: 13, lineHeight: 1, padding: "0 2px", opacity: msg.pinned ? 1 : 0.75 }}>
        {msg.pinned ? "\\u2605" : "\\u22ee"}
      </button>
      {menuOpen && (
        <div style={{ position: "absolute", right: 0, top: 20, zIndex: 22, background: "#23272f",
                      border: "1px solid #3a3f4b", borderRadius: 4, fontSize: 11, minWidth: 110,
                      boxShadow: "0 4px 14px rgba(0,0,0,0.6)" }}>
          {(msg.pinned ? [["unpin", "Unpin"]] : [["pin", "Pin"]])
            .concat(msg.state === "evicted" ? [["restore", "Restore"]] : [])
            .concat(msg.state === "live" && !msg.pinned ? [["evict", "Evict"]] : [])
            .map(([act, label]) => (
            <div key={act} onMouseDown={(e) => e.stopPropagation()}
                 onClick={(e) => { e.stopPropagation(); onAction(msg.eventId as number, act as any); onMenuToggle?.(msg.id); }}
                 style={{ padding: "5px 10px", cursor: "pointer", color: "var(--text)" }}
                 onMouseEnter={e => (e.currentTarget.style.background = "#313742")}
                 onMouseLeave={e => (e.currentTarget.style.background = "transparent")}>
              {label}
            </div>
          ))}
          {msg.state === "evicted" && (
            <div style={{ padding: "4px 10px", fontSize: 9, color: "var(--text3)", borderTop: "1px solid var(--border)" }}>
              {(msg.content ?? "").slice(0, 60) || "[evicted]"}
            </div>
          )}
        </div>
      )}
    </span>
  ) : null;'''

# insertion point: right after the renderedContent useMemo close, BEFORE the tool return
INS_ANCHOR = '''  }, [msg.role, msg.content]);
  if (msg.role === "tool" && msg.toolCall) {'''
INS_NEW = '''  }, [msg.role, msg.content]);
''' + KEBAB + '''
  if (msg.role === "tool" && msg.toolCall) {'''

# tool return: add relative+kebab+narrow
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

# Message type += seq/tokenCount
MT_OLD = '  pinned?:    boolean;  // 152'
MT_NEW = '''  pinned?:    boolean;  // 152
  seq?:       number;   // 161
  tokenCount?: number;  // 161'''

META_OLD = '          const meta = { eventId: it.event_id, state: it.state, pinned: !!it.pinned };'
META_NEW = '          const meta = { eventId: it.event_id, state: it.state, pinned: !!it.pinned, seq: it.seq, tokenCount: it.token_count };'

# --- backend ---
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
ENT_OLD = '''                      "preview": _prev, "thinking": thinking or ""}'''
ENT_NEW = '''                      "preview": _prev, "thinking": thinking or "",
                      "token_count": int(tok or 0)}'''

def main():
    if REV:
        ok = True
        for bak, tgt in ((BAK_S, SC), (BAK_P, PANEL)):
            if bak.exists(): tgt.write_text(bak.read_text())
            else: ok = False
        print("REVERTED (check)" if ok else "ABORT (nothing written): a .bak missing"); return

    ssrc = SC.read_text(); psrc = PANEL.read_text()
    checks = [("sel", ssrc, SEL_OLD), ("unp", ssrc, UNP_OLD), ("stub", ssrc, STUB_OLD), ("ent", ssrc, ENT_OLD),
              ("kebab-old", psrc, KEBAB_OLD), ("ins-anchor", psrc, INS_ANCHOR),
              ("tool", psrc, TOOL_OLD), ("mtype", psrc, MT_OLD), ("meta", psrc, META_OLD)]
    for label, src, a in checks:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return

    # frontend: delete old kebab, insert relocated kebab before tool return, then tool/type/meta
    pout = psrc.replace(KEBAB_OLD, "")                       # remove from after system return
    pout = pout.replace(INS_ANCHOR, INS_NEW)                 # insert before tool return
    pout = pout.replace(TOOL_OLD, TOOL_NEW).replace(MT_OLD, MT_NEW).replace(META_OLD, META_NEW)
    sout = ssrc.replace(SEL_OLD, SEL_NEW).replace(UNP_OLD, UNP_NEW).replace(STUB_OLD, STUB_NEW).replace(ENT_OLD, ENT_NEW)

    # guard: kebab must be defined before the tool return in the OUTPUT
    ki = pout.find("const kebab =")
    ti = pout.find("if (msg.role === \"tool\" && msg.toolCall) {")
    if not (0 < ki < ti):
        print("ABORT (nothing written): kebab not positioned before tool return"); return

    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: kebab relocated before tool return (ki<ti verified); backend token/seq/label; 9 anchors 1x")
        return
    BAK_S.parent.mkdir(parents=True, exist_ok=True)
    BAK_S.write_text(ssrc); SC.write_text(sout)
    BAK_P.write_text(psrc); PANEL.write_text(pout)
    print("APPLIED OK: kebab relocated + seq/tokens header + tool-bubble kebab + narrowed frame + richer evicted label")

main()
