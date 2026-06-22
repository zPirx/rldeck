#!/usr/bin/env python3
"""153: bubble three-dot kebab (pin/unpin/restore) on user+assistant bubbles via real event_id. evict+recall deferred (no endpoint). Hooks-before-return preserved."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
TGT = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre153.bak"

# 1) menu-open state at TOP of MessageBubble (before useRef -> before any early return, 083)
SIG_OLD = '''function MessageBubble({ msg, onToolToggle }: {
  msg: Message;
  onToolToggle?: (msgId: string) => void;
}) {
  const toolRef = useRef<HTMLDivElement>(null);'''
SIG_NEW = '''function MessageBubble({ msg, onToolToggle, onAction }: {
  msg: Message;
  onToolToggle?: (msgId: string) => void;
  onAction?: (eventId: number, action: "pin" | "unpin" | "restore") => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);  // 153: kebab - hook FIRST, before any early return
  const toolRef = useRef<HTMLDivElement>(null);'''

# 2) build the kebab var after the system early-return (so it's in scope for the default return)
SYS_OLD = '''  if (msg.role === "system") {
    return (
      <div className="ap-msg ap-msg--system"
           style={{ fontSize: 9, color: "var(--text3)", fontFamily: "var(--font-mono)", padding: "2px 10px", opacity: 0.85 }}>
        {msg.content}
      </div>
    );
  }'''
SYS_NEW = '''  if (msg.role === "system") {
    return (
      <div className="ap-msg ap-msg--system"
           style={{ fontSize: 9, color: "var(--text3)", fontFamily: "var(--font-mono)", padding: "2px 10px", opacity: 0.85 }}>
        {msg.content}
      </div>
    );
  }
  const kebab = (msg.eventId != null && onAction) ? (
    <span style={{ position: "relative", float: "right", marginLeft: 6 }}>
      <button onClick={() => setMenuOpen(o => !o)} title="turn actions"
              style={{ background: "none", border: "none", color: "var(--text3)", cursor: "pointer",
                       fontSize: 13, lineHeight: 1, padding: "0 2px", opacity: msg.pinned ? 1 : 0.5 }}>
        {msg.pinned ? "\\u2605" : "\\u22ee"}
      </button>
      {menuOpen && (
        <div style={{ position: "absolute", right: 0, top: 18, zIndex: 20, background: "var(--bg2)",
                      border: "1px solid var(--border)", borderRadius: 4, fontSize: 11, minWidth: 110,
                      boxShadow: "0 2px 8px rgba(0,0,0,0.4)" }}>
          {(msg.pinned ? [["unpin", "Unpin"]] : [["pin", "Pin"]])
            .concat(msg.state === "evicted" ? [["restore", "Restore"]] : [])
            .map(([act, label]) => (
            <div key={act} onClick={() => { onAction(msg.eventId as number, act as any); setMenuOpen(false); }}
                 style={{ padding: "5px 10px", cursor: "pointer", color: "var(--text)" }}
                 onMouseEnter={e => (e.currentTarget.style.background = "var(--bg3)")}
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

# 3) graft {kebab} as first child of the default user/assistant return
RET_OLD = '''  return (
    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")}>
      {!isUser && ('''
RET_NEW = '''  return (
    <div className={cn("ap-msg", isUser ? "ap-msg--user" : "ap-msg--assistant")}>
      {kebab}
      {!isUser && ('''

# 4) parent handler + ref (handler defined before reloadHistory -> call via ref, no TDZ)
HND_ANCHOR = '  const reloadHistory = useCallback(() => {'
HND_NEW = '''  const reloadHistoryRef = useRef<null | (() => void)>(null);
  const handleBubbleAction = useCallback((eventId: number, action: "pin" | "unpin" | "restore") => {
    const ep = action === "pin" ? "/pin" : action === "unpin" ? "/unpin" : "/restore";
    fetch(`${AP_BASE}${ep}`, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ turn_ids: [String(eventId)] }) })
      .then(() => { window.dispatchEvent(new Event("autopilot-activity")); reloadHistoryRef.current?.(); })
      .catch(() => {});
  }, []);
  const reloadHistory = useCallback(() => {'''

REF_ANCHOR = '  useEffect(() => { reloadHistory(); }, [reloadHistory]);'
REF_NEW = '''  useEffect(() => { reloadHistoryRef.current = reloadHistory; }, [reloadHistory]);
  useEffect(() => { reloadHistory(); }, [reloadHistory]);'''

MAP_OLD = '          <MessageBubble key={msg.id} msg={msg} onToolToggle={handleToolToggle} />'
MAP_NEW = '          <MessageBubble key={msg.id} msg={msg} onToolToggle={handleToolToggle} onAction={handleBubbleAction} />'

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return
    src = TGT.read_text()
    edits = [("sig", SIG_OLD, SIG_NEW), ("sys", SYS_OLD, SYS_NEW), ("ret", RET_OLD, RET_NEW),
             ("handler", HND_ANCHOR, HND_NEW), ("ref", REF_ANCHOR, REF_NEW), ("map", MAP_OLD, MAP_NEW)]
    for label, old, _ in edits:
        if src.count(old) != 1:
            print(f"ABORT (nothing written): {label} anchor matched {src.count(old)}x (want 1)"); return
    out = src
    for _, old, new in edits:
        out = out.replace(old, new)
    if DRY:
        print("DRY RUN OK (check): 6 anchors 1x each; menuOpen hook is FIRST (before any early return); kebab grafted into default return. Vite validates TS.")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True); BAK.write_text(src); TGT.write_text(out)
    print("APPLIED (check): AutopilotPanel.tsx bubble kebab (pin/unpin/restore) wired (.bak written)")

main()
