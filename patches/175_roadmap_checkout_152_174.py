#!/usr/bin/env python3
"""175: ROADMAP_V2 merge-patch for checkout 152-174 (kebab UI + evicted design shipped)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
TGT = ROOT / "docs/ROADMAP_V2.md"
BAK = ROOT / "docs/.bak/ROADMAP_V2.md.pre175.bak"

# s9: insert the new 152-174 debt block above the 147-149 block (most-recent-first)
S9_ANCHOR = "**New debt (checkout 147-149, history_ui as chat source):**"
S9_INSERT = ('**New debt (checkout 152-174, kebab UI + evicted design SHIPPED):**\n'
             '- KEBAB SHIPPED: reloadHistory single-sources /history_ui (152); bubble three-dot menu pin/unpin/\n'
             '  restore/evict on user/assistant/tool turns via real event_id (153-159); one-open + outside-click\n'
             '  + toggle-close (156-158); seq|tok header (161); evicted dimmed + unified EvictedTag component\n'
             '  (162-174); tool container orange arrow + full width + subtle yellow frame; dots in a fixed right\n'
             '  column (rows width:100%). /evict endpoint mirrors /restore.\n'
             '- recall_turn kebab DEFERRED (read-peek, not a mutation verb; better as inline preview-folded).\n'
             '- FOLDED (in_context=0) turn labeling still owed - only EVICTED handled in chat.\n'
             '- ContextPanel jump-to-message buttons (pinned/compactions) + the Files panel = NEW user-requested\n'
             '  scope; Files is a Phase 5/6 placeholder (loaded_files_in_context unported) - do NOT bolt on early.\n'
             '- dup-cleanup action (context_manifest.is_duplicate_of flagged, never evicted) still owed (Phase 2 tail).\n'
             '- 2 pre-existing console warnings surfaced (not from this work): ContextPanel.tsx:140 missing list key;\n'
             '  WorkshopTab setState-in-render into AutopilotPanelBase - log + fix opportunistically.\n\n')

# s8 Phase 2: note the kebab tail as shipped (anchor on the bubble-kebab frontier line)
S8_OLD = "NEW FRONTIER: bubble three-dot kebab menu (pin/evict/restore/recall + evicted-preview + hover REAL id) via history_ui-as-chat-source (history_ui must EMIT event_id/pinned/state/preview + tool_calls; reloadHistory rebuilt from it - the 083 reload-path, handle with care); then sortable manifest columns. REMAINING: suspend control (compute_suspend_floor), dup-cleanup, Files index.]**"
S8_NEW = "[SHIPPED 152-174: history_ui as complete chat source (148/149) + bubble kebab (pin/unpin/restore/evict) on all turn types via real event_id + evicted design (unified EvictedTag). REMAINING: recall inline-preview, FOLDED labeling, sortable manifest columns, suspend control (compute_suspend_floor), dup-cleanup, Files index, ContextPanel jump-to-message.]**"

def main():
    if REV:
        if not BAK.exists(): print("ABORT (nothing written): no .bak"); return
        TGT.write_text(BAK.read_text()); print("REVERTED (check)"); return
    src = TGT.read_text()
    for label, a in (("s9", S9_ANCHOR), ("s8", S8_OLD)):
        if src.count(a) != 1:
            print(f"ABORT (nothing written): {label} matched {src.count(a)}x (want 1)"); return
    out = src.replace(S9_ANCHOR, S9_INSERT + S9_ANCHOR).replace(S8_OLD, S8_NEW)
    if DRY:
        print("DRY RUN OK (check): s9 152-174 debt block inserted + s8 Phase-2 kebab tail marked shipped (2 anchors 1x)")
        return
    BAK.parent.mkdir(parents=True, exist_ok=True); BAK.write_text(src); TGT.write_text(out)
    print("APPLIED (check): ROADMAP_V2.md s8/s9 updated for kebab+evicted checkout")

main()
