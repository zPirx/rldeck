#!/usr/bin/env python3
"""156: lift kebab open-state to parent (openMenuId) - one menu at a time + outside-click closes. MessageBubble loses local menuOpen, gains menuOpen/onMenuToggle props."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
TGT = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre156.bak"

# 1) MessageBubble signature: add menuOpen + onMenuToggle props; DROP local useState
SIG_OLD = '''function MessageBubble({ msg, onToolToggle, onAction }: {
  msg: Message;
  onToolToggle?: (msgId: string) => void;
  onAction?: (eventId: number, action: "pin" | "unpin" | "restore") => void;
}) {
  const [menuOpen, setMenuOpen] = useState(false);  // 153: kebab - hook FIRST, before any early return
  const toolRef = useRef<HTMLDivElement>(null);'''
SIG_NEW = '''function MessageBubble({ msg, onToolToggle, onAction, menuOpen, onMenuToggle }: {
  msg: Message;
  onToolToggle?: (msgId: string) => void;
  onAction?: (eventId: number, action: "pin" | "unpin" | "restore") => void;
  menuOpen?: boolean;                       // 156: lifted to parent (one-at-a-time)
  onMenuToggle?: (id: string) => void;      // 156
}) {
  const toolRef = useRef<HTMLDivElement>(null);'''

# 2) button toggle -> parent callback; stopPropagation so the doc listener doesn't immediately re-close
BTN_OLD = '''      <button onClick={() => setMenuOpen(o => !o)} title="turn actions"'''
BTN_NEW = '''      <button onClick={(e) => { e.stopPropagation(); onMenuToggle?.(msg.id); }} title="turn actions"'''

# 3) render guard uses the prop
GUARD_OLD = '      {menuOpen && ('
GUARD_NEW = '      {menuOpen && ('   # unchanged token, but keep for count-safety below (we DON'T edit this)

# 4) item click: close via parent (toggle off) instead of setMenuOpen(false)
ITEM_OLD = '            <div key={act} onClick={() => { onAction(msg.eventId as number, act as any); setMenuOpen(false); }}'
ITEM_NEW = '            <div key={act} onClick={(e) => { e.stopPropagation(); onAction(msg.eventId as number, act as any); onMenuToggle?.(msg.id); }}'

# 5) parent: openMenuId state + outside-click effect. Insert before reloadHistoryRef (known anchor).
PAR_ANCHOR = '  const reloadHistoryRef = useRef<null | (() => void)>(null);'
PAR_NEW = '''  const [openMenuId, setOpenMenuId] = useState<string | null>(null);  // 156: one kebab open at a time
  useEffect(() => {
    if (openMenuId == null) return;
    const close = () => setOpenMenuId(null);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [openMenuId]);
  const reloadHistoryRef = useRef<null | (() => void)>(null);'''

# 6) map call: thread menuOpen + onMenuToggle
MAP_OLD = '          <MessageBubble key={msg.id} msg={msg} onToolToggle={handleToolToggle} onAction={handleBubbleAction} />'
MAP_NEW = '          <MessageBubble key={msg.id} msg={msg} onToolToggle={handleToolToggle} onAction={handleBubbleAction}\n            menuOpen={openMenuId === msg.id} onMenuToggle={(id) => setOpenMenuId(cur => cur === id ? null : id)} />'

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return
    src = TGT.read_text()
    edits = [("sig", SIG_OLD, SIG_NEW), ("btn", BTN_OLD, BTN_NEW),
             ("item", ITEM_OLD, ITEM_NEW), ("parent", PAR_ANCHOR, PAR_NEW), ("map", MAP_OLD, MAP_NEW)]
    for label, old, _ in edits:
        if src.count(old) != 1:
            print(f"ABORT (nothing written): {label} anchor matched {src.count(old)}x (want 1)"); return
    out = src
    for _, old, new in edits:
        out = out.replace(old, new)
    if DRY:
        print("DRY RUN OK (check): 5 anchors 1x; local menuOpen removed, parent openMenuId + outside-click effect, props threaded")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True); BAK.write_text(src); TGT.write_text(out)
    print("APPLIED (check): kebab single-open + outside-click close (.bak written)")

main()
