#!/usr/bin/env python3
"""164: drop green [evicted] in menu header + the [evicted: seq N - kind] message text (EVICTED tag covers it)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
SC = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"
PANEL = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK_S = ROOT / "docs/.bak/store_compaction.py.pre164.bak"
BAK_P = ROOT / "docs/.bak/AutopilotPanel.tsx.pre164.bak"

# backend: evicted turn shows empty content (the frontend EVICTED tag is the signal)
STUB_OLD = '''            _kind = "tool" if role == "tool_result" else role
            if in_ctx == 2 and not pinned:
                content = f"[evicted: seq {seq} - {_kind}]"'''
STUB_NEW = '''            if in_ctx == 2 and not pinned:
                content = ""'''

# frontend: drop the green [evicted] from the menu header
HDR_OLD = '''            seq {msg.seq ?? "?"} | {msg.tokenCount ?? 0} tok
            {msg.state === "evicted" && <span style={{ marginLeft: 6, color: "var(--accent)" }}>[evicted]</span>}'''
HDR_NEW = '''            seq {msg.seq ?? "?"} | {msg.tokenCount ?? 0} tok'''

def main():
    if REV:
        ok = True
        for bak, tgt in ((BAK_S, SC), (BAK_P, PANEL)):
            if bak.exists(): tgt.write_text(bak.read_text())
            else: ok = False
        print("REVERTED" if ok else "ABORT (nothing written): a .bak missing"); return

    ssrc = SC.read_text(); psrc = PANEL.read_text()
    for label, src, a in [("stub", ssrc, STUB_OLD), ("hdr", psrc, HDR_OLD)]:
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return
    sout = ssrc.replace(STUB_OLD, STUB_NEW)
    pout = psrc.replace(HDR_OLD, HDR_NEW)
    if DRY:
        print("MAGNIFYING_GLASS DRY RUN OK: 2 anchors 1x; evicted content emptied + green [evicted] removed")
        return
    BAK_S.parent.mkdir(parents=True, exist_ok=True)
    BAK_S.write_text(ssrc); SC.write_text(sout)
    BAK_P.write_text(psrc); PANEL.write_text(pout)
    print("APPLIED OK: [evicted] text dropped from menu + messages")

main()
