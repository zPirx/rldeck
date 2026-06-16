#!/usr/bin/env python3
"""Checkout 052-054: amend ROADMAP_V2.md - panel shipped to s4, new s8 frontier, s9 debt, s2 tag."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NN = "054"
TARGET = ROOT / "ROADMAP_V2.md"
if not TARGET.exists():
    TARGET = ROOT / "docs/ROADMAP_V2.md"
BAK_DIR = ROOT / "docs/.bak"
BAK = BAK_DIR / f"ROADMAP_V2.md.pre{NN}.bak"
CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"

EDITS = [
    (
        "- **Context Management = ONE merged Workshop panel**",
        "- **Context Management = ONE merged Workshop panel** [SHIPPED 052-053; skill store split to its OWN panel]",
        "s2 shipped tag",
    ),
    (
        "Remaining frontier -> the Context Management React panel (s2 decision, 043)",
        "SHIPPED 052-053 the Context Management panel (three-mode Workshop button; single-column accordions: Instructions w/ inline /system_prompt edit, Chat manifest, Compactions via /summaries, Files/Skills reserved; token composition %). Remaining frontier -> n_ctx surfacing + budget gauge, compact-now endpoint + autopilot-header compact/suspend controls, token memo (per-turn %), Files index, Skills, evict/restore/pin endpoints",
        "s8 Phase 2 shipped + new frontier",
    ),
    (
        "- SSE tool-calling loop (`_run_agent_loop`, max 10 rounds)",
        "- **Context Management panel (SHIPPED 052-053):** three-mode Workshop center (Live Dashboard | Preset Studio | Context Management); single-column foldable sections (Instructions w/ inline /system_prompt edit, Files/Skills reserved, Chat manifest w/ resize, Compactions); header token composition % bar; auto-poll, no refresh button. GET /api/autopilot/summaries (list_summaries).\n- SSE tool-calling loop (`_run_agent_loop`, max 10 rounds)",
        "s4 baseline bullet",
    ),
    (
        "**New debt (checkout 047-050):**",
        "**New debt (checkout 052-053):**\n- Context panel: chat input-row count + thinking-toggle states NOT persisted (AutopilotPanel localStorage gap).\n- Switching INTO Workshop auto-scrolls chat to bottom (029 autoscroll fires on mount/visibility) - scope to new-message/streaming only.\n- n_ctx still not surfaced -> budget gauge + suspend floor (compute_suspend_floor) deferred; pull from llama.cpp /props when the server is up.\n- compact-now endpoint (POST /compact -> compact_messages on demand) + autopilot-header compact/suspend controls - owed (s8).\n- summaries CREATE TABLE lacks in_context though the assembler SELECTs s.in_context - confirm on disk / ALTER (like conflicts_json); list_summaries avoids it.\n- token memo (_tok_memo per-event tokens) for per-turn/per-section attribution - owed (Step 2 remainder).\n- Files index (loaded_files_in_context adapt) + Skills section + evict/restore/pin endpoints (read-only today) - owed.\n- Monaco editor panel: deferred/low-priority (inline .md/text edit covers it); its own panel if ever.\n- Preset Studio: add a toggle to move the Monaco editor to the bottom (vertical split) - horizontal-space relief.\n\n**New debt (checkout 047-050):**",
        "s9 new debt block",
    ),
]


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"

    if mode == "--revert":
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no backup {BAK}")
            return
        TARGET.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"{CHECK} REVERTED {TARGET.name} from {BAK.name}")
        return

    text = TARGET.read_text(encoding="utf-8")

    if "[SHIPPED 052-053" in text or "New debt (checkout 052-053)" in text:
        print(f"{CROSS} ABORT (nothing written): roadmap already amended (idempotency)")
        return

    for old, _new, label in EDITS:
        n = text.count(old)
        if n != 1:
            print(f"{CROSS} ABORT (nothing written): anchor '{label}' matched {n}x (expected 1)")
            return

    new_text = text
    for old, new, _label in EDITS:
        new_text = new_text.replace(old, new, 1)

    delta = new_text.count(chr(10)) - text.count(chr(10))

    if mode == "--dry-run":
        print(f"{GLASS} {CHECK} DRY RUN OK - 4 anchors matched 1x; +{delta} lines; no write")
        return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(text, encoding="utf-8")
    TARGET.write_text(new_text, encoding="utf-8")
    print(f"{CHECK} APPLIED {TARGET.name} (4 edits, +{delta} lines; .bak -> {BAK.name})")


if __name__ == "__main__":
    main()
