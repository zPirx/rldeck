#!/usr/bin/env python3
"""204: context-management.md - H4 reality (fork paths dead, engine = agentkern),
today's insights, single-source intent."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "docs/concepts/context-management.md"
BAK = ROOT / "docs/.bak/context-management.md.pre204.bak"
DRY = "--dry-run" in sys.argv

OLD_HEAD = "# Context Management (rldeck)"
NEW_HEAD = """# Context Management (rldeck)

> **H4 NOTE (2026-07-05, patches 192-193):** the context ENGINE described below
> now lives in agentkern (~/Progs/craftwerk/agentkern/) - the rldeck fork
> (autopilot/store/*, autopilot/context/*, codec) is DELETED. Code anchors in
> this doc are HISTORICAL; live anchors: agentkern.store_compaction (assembler),
> agentkern.session_store, agentkern.ai_client (sweeps 529-612),
> services/autopilot_codec.py (the host edge). The DEEP model is craftwerk's
> concepts/context-management.md (mature, last-verified 583); SINGLE-SOURCE
> INTENT: this doc reduces to host-specifics + a link once craftwerk's docs/
> backup decision lands (docs/ there is gitignored - do not single-source into
> an unbacked-up folder).
>
> **LIVE STATE + OWED (session 196-203):**
> - SWEEPS OFF since 192 (ephemeral sweep 126 + size cap 136 purged with the
>   fork; agentkern's 582/583 twins NOT yet wired) - every agent session
>   accretes unswept whales. 194 = overdue frontier.
> - 194 DESIGN: sweeps are self.-bound AgentLoop methods; rldeck bypasses
>   AgentLoop. Target = ContextHygiene service in agentkern (loop-independent
>   sweep/cap/dedup + hygiene_report bus event); rldeck SSE loop = first
>   consumer. See concepts/sota-methods.md s5.
> - LADDER OWED (from agentkern, AFTER contract seam): L2 rollup, L3 delete +
>   carve-out, drop/hide family, snapshots, staleness score, secret redaction,
>   KB memory. sota-methods.md s4.
> - Live-turn chain VERIFIED (seq 232-235): dispatch -> agentkern save_turns ->
>   role tool_result -> history_ui render."""

def main():
    src = F.read_text()
    n = src.count(OLD_HEAD)
    print(f"anchor x{n}")
    if n != 1:
        print("\u274c ABORT (nothing written): anchor count != 1"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, BAK)
    F.write_text(src.replace(OLD_HEAD, NEW_HEAD, 1))
    print("\u2705 APPLIED patches/204 -> context-management.md (H4 note + live state)")

if __name__ == "__main__":
    main()
