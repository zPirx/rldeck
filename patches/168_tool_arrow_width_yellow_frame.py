#!/usr/bin/env python3
"""168: tool container - orange < prefix (mirrors assistant), full width matching agent bubbles, very subtle yellow frame."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak/AutopilotPanel.tsx.pre168.bak"

# tool row: add orange prefix before the frame, let frame fill width
ROW_OLD = '''        {kebab}
        <div style={{ opacity: msg.state === "evicted" ? 0.5 : 1 }}>
          <ToolFrame frame={msg.toolCall} evicted={msg.state === "evicted"} onToggle={() => onToolToggle?.(msg.id)} />
        </div>'''
ROW_NEW = '''        {kebab}
        <span className="ap-msg-prefix" style={{ color: "#f59e0b" }}>{"<"}</span>
        <div style={{ opacity: msg.state === "evicted" ? 0.5 : 1, flex: 1 }}>
          <ToolFrame frame={msg.toolCall} evicted={msg.state === "evicted"} onToggle={() => onToolToggle?.(msg.id)} />
        </div>'''

# tool row outer div: flex so prefix + frame sit on a row, frame fills remaining width
ROWDIV_OLD = '''           style={{ position: "relative", paddingRight: 26, width: "100%",
                    zIndex: menuOpen ? 30 : "auto" }}>'''
ROWDIV_NEW = '''           style={{ position: "relative", paddingRight: 26, width: "100%",
                    display: "flex", alignItems: "flex-start", gap: 4,
                    zIndex: menuOpen ? 30 : "auto" }}>'''

# ToolFrame outer: subtle yellow border
TF_OLD = '    <div className={cn("ap-tool-frame", frame.status === "running" && "ap-tool-frame--running")}>'
TF_NEW = '    <div className={cn("ap-tool-frame", frame.status === "running" && "ap-tool-frame--running")} style={{ border: "1px solid rgba(245, 200, 66, 0.18)" }}>'

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        PANEL.write_text(BAK.read_text()); print("REVERTED"); return
    src = PANEL.read_text()
    checks = [("row", ROW_OLD), ("rowdiv", ROWDIV_OLD), ("tf", TF_OLD)]
    for label, a in checks:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return
    out = src.replace(ROW_OLD, ROW_NEW).replace(ROWDIV_OLD, ROWDIV_NEW).replace(TF_OLD, TF_NEW)
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 3 anchors 1x; orange < prefix, flex full-width frame, subtle yellow border")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); PANEL.write_text(out)
    print("APPLIED OK: tool container arrow + width + yellow frame")

main()
