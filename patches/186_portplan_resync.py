#!/usr/bin/env python3
"""Resync AUTOPILOT_PORT_PLAN.md to HEAD 185: panel+manifest shipped, rldeck-original divergences logged, stamps bumped. (gotcha: anchors from pasted copy - cat -A if a count is off)"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "docs" / "AUTOPILOT_PORT_PLAN.md"
BAK = ROOT / "docs" / ".bak" / "AUTOPILOT_PORT_PLAN.md.pre186.bak"

CHECK = "\u2705"   # green check
CROSS = "\u274c"   # red cross
GLASS = "\U0001f50d"  # magnifying glass

# (anchor, replacement, expected_count) - each anchor a short single-line ASCII substring
EDITS = [
    ("STATUS (2026-06-16):",
     "STATUS (2026-06-24):", 1),
    ("patches 5-6 are the remaining port.",
     "the patch-4 tail + all panel React surfaces SHIPPED (047-185); patches 5-6 "
     "(one-gate ToolRegistry + sandbox_policy + secret_scan + skills + findings->run_id) "
     "are the remaining port.", 1),
    ("tracked separately from this backend.",
     "tracked separately from this backend. [PANEL SHIPPED 052-185: three-mode Workshop "
     "panel, manifest token column, jump-to-seq, structured compactions table, "
     "chat-bubble + compaction previews.]", 1),
    ("Build the React surfaces: the ROADMAP-s2 Context Management panel over",
     "Build the REMAINING React surfaces (the Context Management panel SHIPPED 052-185) - "
     "the skill/tool store - over", 1),
    ("Verified against patches 006/007, 020-024, 030-031b, 037-043.",
     "Verified against patches 006/007, 020-024, 030-031b, 037-185.", 1),
    # rldeck-ORIGINAL divergences (no dev-center source) - append after the eviction!=snapshot bullet
    ("(Recorded - 037 correction.)",
     "(Recorded - 037 correction.)\n"
     "- **rldeck-ORIGINAL context hygiene (NO dev-center source).** Driven by the "
     "local-llama VRAM cliff + the 43k-whale bug, rldeck added what dev-center defers:\n"
     "  ephemeral introspection sweep (126, auto-collapse read-only tool results at "
     "turn-end), turn-end size cap (136, auto-evict oversized non-ephemeral whales), "
     "get_context_status budget tool (134), n_ctx budget gauge + hard_context_floor "
     "(137/142), and the agent keep-from LLM resolver (086/087 - dev-center only SPECS "
     "this as 'Semantic compaction V1'). Candidates to feed back upstream "
     "(see docs/RLDECK_LEARNINGS_FOR_DEVCENTER.md).", 1),
]

def main():
    apply = "--dry-run" not in sys.argv
    revert = "--revert" in sys.argv

    if revert:
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak at {BAK}")
            return
        TARGET.write_text(BAK.read_text())
        print(f"REVERTED {TARGET.name} from {BAK.name} {CHECK}")
        return

    src = TARGET.read_text()
    for anchor, _repl, want in EDITS:
        got = src.count(anchor)
        if got != want:
            print(f"{CROSS} ABORT (nothing written): anchor x{got}!={want}: {anchor[:48]!r}")
            return

    out = src
    for anchor, repl, _ in EDITS:
        out = out.replace(anchor, repl, 1)

    if not apply:
        print(f"{GLASS} DRY RUN OK {CHECK}  {len(EDITS)} edits matched in {TARGET.name}")
        return

    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src)
    TARGET.write_text(out)
    print(f"APPLIED {CHECK}  {len(EDITS)} edits -> {TARGET.name} (+{len(out)-len(src)} chars); .bak written")

if __name__ == "__main__":
    main()
