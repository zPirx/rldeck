#!/usr/bin/env python3
"""Checkout 186-190: ROADMAP s9 debt strikes (backfill/dup/folded resolved) + per-tool-listing owed; s8 Phase 4 gains the tool-store-on-registry item. Merge-patch, dry-run first."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "docs" / "ROADMAP_V2.md"
BAK = ROOT / "docs" / ".bak" / "ROADMAP_V2.md.pre191.bak"
CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"

S9_ANCHOR = "## 9. LOOSE ENDS (live debt)"
S9_INSERT = '''## 9. LOOSE ENDS (live debt)

**New (checkout 186-190, panel unify + dup-cleanup + backfill):**
- RESOLVED: the "?" folded column (186 backfilled 152 NULL token_count rows; new folds self-heal).
- RESOLVED: dup-cleanup (187 cleanup_duplicates tool + /cleanup_dupes; evicts flagged live dups, reversible/pinned-safe). The 042 "flagged but never evicted" thread is closed.
- RESOLVED-BY-DESIGN: FOLDED (in_context=0) chat labeling - the CompactionContainer (175-185) already shows folds (title + seq range + token delta); the assembler drops in_context=0 turns (bounded-DOM), so there is no folded bubble to label. Do NOT re-inject folded turns to label them.
- **Per-tool listing in the Tool schemas section (buildable now).** Section shows aggregate (29 tools / 3121 tok). Add a per-tool schema-token table (name + tokens, mirror the Chat/Pinned tables). Backend: an endpoint returning [(name, schema_tokens, group)]. Cost is FLAT (max find_training_runs 293 = 9%, median ~95) so this informs FOCUS/security grouping, NOT a token win. 7 natural groups: context-mgmt(8: context_manifest/pin/unpin/recall_turn/cleanup_duplicates/evict/restore/get_context_status), run-inspect(6: get_training_log/get_event_log/find_training_runs/get_run_details/get_run_summary/compare_training_runs), run-lifecycle(4: start/stop/delete_run/resume_or_finetune_run), live-train(1: update_live_hyperparameter), presets(6: list/get_preset/list/update_parameter/create/delete_preset), system/self(3: get/update_system_prompt/request_interim_summary), status(1: get_status).
- **Instructions sub-container** - when /context emits mode_prompt / ruleset_prompt (Phase 4 mode dropdown / Phase 7 rulesets), Instructions becomes a parent with system-prompt + mode + ruleset as indented children (same pattern as Chat->Pinned/Compactions). Flat "1 source" correct until then.
- Files (loaded_files_in_context port) -> Phase 5/6 placeholder; Skills (skill port) -> Phase 4. Both render correct empty; bodies populate when the ports land.

'''

# Phase 4 gains a tool-store bullet (rides on the ToolRegistry it already specs)
P4_ANCHOR = "- Skills: port `skills.py`/`store_skills.py` (bracketed governed spans); a tool/skill\n  store (the dev-center analog)."
P4_INSERT = ("- Skills: port `skills.py`/`store_skills.py` (bracketed governed spans); a tool/skill\n"
             "  store (the dev-center analog).\n"
             "- **Tool store (rides the ToolRegistry; do NOT build before it).** Once the 29 tools are\n"
             "  Tool subclasses with `to_schema()` (single source), a store can enable/disable/group them\n"
             "  via an overlay (mirror the skill enable/disable = agent.json overlay pattern), gated per\n"
             "  agent_mode. Rationale is FOCUS + security (mode-scoped tool sets), NOT tokens (schema cost\n"
             "  is flat ~3.1k, no whale). Per-tool listing (s9) is the cheap precursor. Groups in s9.")

EDITS = [(S9_ANCHOR, S9_INSERT, 1), (P4_ANCHOR, P4_INSERT, 1)]


def main():
    dry = "--dry-run" in sys.argv
    revert = "--revert" in sys.argv
    if revert:
        if not BAK.exists():
            print(f"{CROSS} ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print(f"REVERTED {CHECK}"); return

    src = TGT.read_text()
    for anchor, _, want in EDITS:
        got = src.count(anchor)
        if got != want:
            print(f"{CROSS} ABORT (nothing written): anchor x{got}!={want}: {anchor[:50]!r}"); return
    out = src
    for anchor, repl, _ in EDITS:
        out = out.replace(anchor, repl, 1)

    if dry:
        print(f"{GLASS} DRY RUN OK {CHECK}  {len(EDITS)} edits (s9 debt + Phase 4 tool-store); +{len(out)-len(src)} chars")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src); TGT.write_text(out)
    print(f"APPLIED {CHECK}  ROADMAP s9 + Phase 4 updated (+{len(out)-len(src)} chars); .bak written")


if __name__ == "__main__":
    main()
