#!/usr/bin/env python3
"""206: V3 - restore 4 over-compressed V2 items; sweep ROADMAP_V2 refs
(session_start.sh + READ_FIRST.md live lines)."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv

V3 = ROOT / "docs/ROADMAP_V3.md"
A_V3 = "**Owed decisions (resolve at implementation):**"
INS_V3 = """**Carried scope (user-directed, V2 restructure frontier - not shipped):**
- Chat/settings restructure: UI section (Input Rows + serverlog controls,
  server-backed); session manager (new/load/delete, modal first); Talk/Agent
  mode dropdown (Plan = post-195 gate); Identity section; "Hardware" rename.
- Constitution clarify (0.1): runs stay GLOBALLY owned; gallery is NEVER
  session-scoped - declutter = a FILTER over binding/game/run_group.
- Proactive-seam PUSH channel needed at Phase 5: feed_event is passive
  (appends _event_log, nothing consumes) - watchdogs need a real push into
  the chat/agent.
- 137 edge: recent-whale-cant-fold -> recent-whale EVICT fallback owed.

**Owed decisions (resolve at implementation):**"""

FILES = {
    "session_start.sh": [("docs/ROADMAP_V2.md", "docs/ROADMAP_V3.md")],
    "docs/READ_FIRST.md": [("ROADMAP_V2.md", "ROADMAP_V3.md")],
}

def main():
    src = V3.read_text()
    n = src.count(A_V3)
    print(f"V3 anchor x{n}")
    ok = (n == 1)
    for f, subs in FILES.items():
        t = (ROOT / f).read_text()
        for old, new in subs:
            c = t.count(old)
            print(f"{f}: '{old}' x{c}")
            if c < 1: ok = False
    if not ok:
        print("\u274c ABORT (nothing written)"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK"); return
    bakdir = ROOT / "docs/.bak"
    bakdir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(V3, bakdir / "ROADMAP_V3.md.pre206.bak")
    V3.write_text(src.replace(A_V3, INS_V3, 1))
    for f, subs in FILES.items():
        p = ROOT / f
        shutil.copy2(p, bakdir / (p.name + ".pre206.bak"))
        t = p.read_text()
        for old, new in subs:
            t = t.replace(old, new)
        p.write_text(t)
    print("\u2705 APPLIED patches/206: V3 +14 lines, V2 refs swept (2 files)")

if __name__ == "__main__":
    main()
