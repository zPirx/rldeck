#!/usr/bin/env python3
"""135: checkout 125-134 - roadmap s4 baseline line + s9 debt block + s3 ledger stamp;
READ_FIRST s14 constructor-signature scar. Doc merge-patch, .bak-guarded, idempotent."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RM   = ROOT / "docs/ROADMAP_V2.md"
RF   = ROOT / "docs/READ_FIRST_CLAUDE.md"
BAKD = ROOT / "docs/.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

RM_EDITS = [
    # s4 baseline: new SHIPPED line after the 124 bullet
    ("FOLLOWUP_015 'won't auto-fold' bug. Panel `/manifest` endpoint unchanged.",
     "FOLLOWUP_015 'won't auto-fold' bug. Panel `/manifest` endpoint unchanged.\n"
     "- **Context UX + budget keystone (SHIPPED 125-134):** ephemeral introspection sweep\n"
     "  (EPHEMERAL_TOOLS + append_message hook: keep-latest mid-turn, full collapse at turn-end,\n"
     "  store_files.live_tool_result_ids; cured the manifest-whale 43k bloat, 0.7); per-turn\n"
     "  token_count (count_text at save) + manifest token field + real summary/folded tokens;\n"
     "  Context panel - unified headers (green tokens/% stacked, count badges), sortable Chat\n"
     "  token column, grey pinned tokens (subset, not summed), compaction folded->summary, dark\n"
     "  pin buttons; section open-state + resize heights server-backed (usePersistentState,\n"
     "  cold-start unfold fixed); chat input editable while streaming; scroll wheel-interrupt\n"
     "  (position-only, 80->16); `get_context_status` agent tool (used/n_ctx/headroom/threshold\n"
     "  through the one gate - the budget keystone)."),
    # s9: new debt block prepended above the 124 block
    ("**New debt (checkout 124, context bloat root-cause + 103-123 roadmap catch-up):**",
     "**New debt (checkout 125-134, context UX + budget keystone):**\n"
     "- Keystone is IN but unused by reactions: wire `get_context_status` into the proactive seam\n"
     "  (metrics_ws.py:152) + a per-result SIZE CAP so one heavy tool can't blow n_ctx in a single\n"
     "  turn; then compute_suspend_floor (n_ctx now reachable via routers.llm.get_server_props).\n"
     "- Protected-recent gauge band owed: show keep_recent (unfoldable) on the budget bar (needs\n"
     "  keep_recent_tokens surfaced to the frontend) so 'why didn't it compact' is visible.\n"
     "- Bubble kebab + evicted/folded LABELING in chat still owed (history_ui-as-chat-source; 083).\n"
     "- Files container still a placeholder (loaded_files_in_context port, Phase 5/6).\n"
     "- list_summaries.folded_tokens under-reports pre-129 folds (NULL token_count->0); a one-off\n"
     "  backfill of chat_turns.token_count fixes historical rows.\n"
     "- count_message still undercounts dense JSON ~45% (estimate path); count_text (save/per-row)\n"
     "  is fine. keep-from over-protect + keep_recent=20000 in estimate-space (carryover) - lower\n"
     "  priority now the ephemeral sweep removes recent whales before a fold is needed.\n\n"
     "RESOLVED this checkout (125-134): the 43k context-bloat whale (126); panel token-blindness\n"
     "(129/131); 'tok'/ad-hoc headers (127); sections re-opening on cold start + resize loss\n"
     "(132/133); chat input locked during streaming (125); autoscroll un-interruptible by the\n"
     "wheel (130); agent blind to its own budget (134).\n\n"
     "**New debt (checkout 124, context bloat root-cause + 103-123 roadmap catch-up):**"),
    # s3 concept-ledger stamp
    ("pin/recall/keep-from sections owed) |",
     "pin/recall/keep-from + ephemeral-sweep/token-column/budget-tool (126/129/134) sections owed) |"),
]

RF_EDIT = (
    "also stopped a no-op patch (the preview was already capped [:80]).",
    "also stopped a no-op patch (the preview was already capped [:80]).\n\n"
    "- A smoke that INSTANTIATES a class must use its real constructor signature - assuming\n"
    "  AutopilotManager() was parameterless broke a smoke (needs training_manager_ref; pass None\n"
    "  for store-only paths). Grep `def __init__` before writing `Cls()` in a smoke.",
)

def build():
    rm = RM.read_text(encoding="utf-8"); rf = RF.read_text(encoding="utf-8")
    if "SHIPPED 125-134" in rm:
        return None, None, "roadmap already carries 125-134 (skip)"
    for old, _ in RM_EDITS:
        if rm.count(old) != 1:
            return None, None, f"ROADMAP anchor count {rm.count(old)} != 1 for: {old[:44]}..."
    if rf.count(RF_EDIT[0]) != 1:
        return None, None, f"READ_FIRST anchor count {rf.count(RF_EDIT[0])} != 1"
    for old, new in RM_EDITS:
        rm = rm.replace(old, new, 1)
    rf = rf.replace(RF_EDIT[0], RF_EDIT[1], 1)
    return rm, rf, "ROADMAP s4+s9+s3 + READ_FIRST s14 scar"

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        ok = []
        for p in (RM, RF):
            b = BAKD / (p.name + ".pre135.bak")
            if b.exists(): p.write_text(b.read_text(encoding="utf-8"), encoding="utf-8"); ok.append(p.name)
        print(f"{CHECK} REVERTED {', '.join(ok)}" if ok else f"{CROSS} ABORT (nothing written): no .pre135 .bak")
        return
    rm, rf, note = build()
    if rm is None:
        print(f"{CROSS} ABORT (nothing written): {note}"); return
    if mode == "--dry-run":
        print(f"{GLASS} DRY RUN OK - {note}"); return
    BAKD.mkdir(parents=True, exist_ok=True)
    (BAKD / (RM.name + ".pre135.bak")).write_text(RM.read_text(encoding="utf-8"), encoding="utf-8")
    (BAKD / (RF.name + ".pre135.bak")).write_text(RF.read_text(encoding="utf-8"), encoding="utf-8")
    RM.write_text(rm, encoding="utf-8"); RF.write_text(rf, encoding="utf-8")
    print(f"{CHECK} APPLIED 135 - {note}; .bak -> docs/.bak/*.pre135.bak")

main()
