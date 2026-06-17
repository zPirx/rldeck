#!/usr/bin/env python3
"""patch067: history loads async AFTER mount, so restoring scroll on mount hit an EMPTY container (clamped to top); then content-load fired the smooth scroll. Fix: restore once when messages first appear (instant), smooth-scroll only for later updates and only if near bottom. .tsx anchor-count validated, HMR-verified."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend/src/components/workshop/AutopilotPanel.tsx"
BAK = ROOT / "docs/.bak" / "AutopilotPanel.tsx.pre067.bak"

EDITS = [
("refs",
 '''  const lastMsgLen = messages.length ? (messages[messages.length - 1].content?.length ?? 0) : 0;''',
 '''  const convRef = useRef<HTMLDivElement>(null);
  const restoredRef = useRef(false);
  const atBottomRef = useRef(sessionStorage.getItem("ap_at_bottom") !== "0");
  const lastMsgLen = messages.length ? (messages[messages.length - 1].content?.length ?? 0) : 0;'''),

("effect",
 '''    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });''',
 '''const el = convRef.current;
    if (el && !restoredRef.current) {
      if (messages.length === 0) return;            // wait for /history to render
      restoredRef.current = true;
      requestAnimationFrame(() => {
        const saved = Number(sessionStorage.getItem("ap_scroll") || 0);
        el.scrollTop = saved > 0 ? Math.min(saved, el.scrollHeight) : el.scrollHeight;
      });
      return;
    }
    if (atBottomRef.current) chatEndRef.current?.scrollIntoView({ behavior: "smooth" });'''),

("container",
 '''      <div className="ap-conversation">''',
 '''      <div className="ap-conversation" ref={convRef} onScroll={(e) => { const el = e.target as HTMLDivElement; const ab = el.scrollHeight - el.scrollTop - el.clientHeight < 80; atBottomRef.current = ab; sessionStorage.setItem("ap_scroll", String(el.scrollTop)); sessionStorage.setItem("ap_at_bottom", ab ? "1" : "0"); }}>'''),
]

CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"

    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no backup at {BAK}")
            return
        TARGET.write_text(BAK.read_text())
        print(f"{CHECK} REVERTED AutopilotPanel.tsx from {BAK.name}")
        return

    src = TARGET.read_text()
    if "restoredRef" in src:
        print(f"{CROSS} ABORT (nothing written): restoredRef already present (idempotent guard)")
        return
    for stale in ("didMountRef", "atBottomRef", '"ap_scroll"'):
        if stale in src:
            print(f"{CROSS} ABORT (nothing written): leftover '{stale}' - revert 064/066 first")
            return

    new = src
    for name, anchor, repl in EDITS:
        c = new.count(anchor)
        if c != 1:
            print(f"{CROSS} ABORT (nothing written): {name} anchor count {c} != 1")
            return
        new = new.replace(anchor, repl, 1)

    added = new.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print(f"{GLASS} dry-run: 3 anchors matched once; restore-after-history + near-bottom guard (+{added} lines)")
        print(f"{CHECK} DRY RUN OK")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TARGET.write_text(new)
    print(f"{CHECK} APPLIED: scroll restores once after history renders; no mount animation (+{added} lines); backup {BAK.name}")


if __name__ == "__main__":
    main()
