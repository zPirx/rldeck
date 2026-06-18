#!/usr/bin/env python3
"""094: ROADMAP_V2 merge - 085-093 shipped (s3/s4/s8), s9 debt, baseline bump."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
F = ROOT / "docs" / "ROADMAP_V2.md"

A_OLD = "shipped 037-083 (doc LAGGING - eviction/gauge/n_ctx/container/tails sections owed)"
A_NEW = "shipped 037-093 (doc LAGGING - eviction/gauge/container/tails/pin/recall/keep-from sections owed)"

B_OLD = "MessageBubble hooks-first crash fix (083)."
B_NEW = """MessageBubble hooks-first crash fix (083).
- **Context pin/recall + agent keep-from (SHIPPED 085-093):** find_cut_point whole-turn
  fallback + retire forced keep_recent (085); agent keep-from seam + LLM resolver so the
  agent protects recent turns from a fold, deterministic fallback, opts.agent_keep_from
  default-on (086/087); set_pinned + pin_context/unpin_context + recall_turn (transient
  peek) tools through the gate (088/089); POST /pin /unpin /restore endpoints (091);
  ContextPanel pin/restore buttons + Pinned container + hover-id + persisted resize (090/092);
  chat resync on autopilot-activity/turn-end clears stale [evicted] (093)."""

C_OLD = "suspend control (compute_suspend_floor), tail pull-back (whole turns), dup-cleanup, Files index.]**"
C_NEW = ("[085-093 SHIPPED: whole-turn cut + agent keep-from (085-087); pin/unpin/recall tools + "
         "/pin /unpin /restore endpoints (088-091); ContextPanel pin/restore UI + Pinned container "
         "+ hover-id + resize-persist (090/092); chat resync clears stale [evicted] (093). NEW FRONTIER: "
         "bubble three-dot kebab menu (pin/evict/restore/recall + evicted-preview + hover REAL id) via "
         "history_ui-as-chat-source (history_ui must EMIT event_id/pinned/state/preview + tool_calls; "
         "reloadHistory rebuilt from it - the 083 reload-path, handle with care); then sortable manifest "
         "columns. REMAINING: suspend control (compute_suspend_floor), dup-cleanup, Files index.]**")

D_OLD = """## 9. LOOSE ENDS (live debt)

**New debt (checkout 070-083, compaction container):**"""
D_NEW = """## 9. LOOSE ENDS (live debt)

**New debt (checkout 085-093, pin/recall/keep-from + panel UI):**
- Bubble-level context UI owed: three-dot kebab menu (pin/unpin/evict/restore/recall) +
  evicted-PREVIEW container + hover REAL id. Blocked on history_ui-as-chat-source: get_history
  returns id-less LLM dicts and chat ids are synthetic h<i>. history_ui already SELECTs
  event_id/pinned/in_context but does NOT emit them and lacks tool_calls/tool_call_id - enrich it
  + rebuild reloadHistory from it (083 reload-path risk).
- Evicted bubble shows only the stub - history_ui should return a content PREVIEW for in_context=2
  turns so the user knows what to restore.
- Sortable manifest columns (seq/role/state/flags/pinned/preview) - owed (user-requested).
- Four panel settings reset on a SYSTEM REBOOT (LLM model selector, server-log strip rows/font,
  ContextPanel Section open-state): code uses localStorage with stable keys (correct) - cause is
  likely the browser clearing site-data on close (launcher grep clean). VERIFY next reboot via
  DevTools Application->Local Storage; keys gone -> env, not code; present-but-default -> startup
  override to chase. useResizable height now persists (090).
- Hard-limit (n_ctx) restore guard: a restore that would exceed n_ctx should fold unpinned older
  turns to make room, else block with a clear in-chat reason - NO force-overflow button. Blocked
  on surfacing n_ctx (compute_suspend_floor).
- Pinned turn inside a fold region is summarized AND kept live (mild dup) - exclude pinned from
  to_summarize once the in-memory message carries pinned (needs _message_from_row enrichment).

**New debt (checkout 070-083, compaction container):**"""

F_OLD = "**Baseline committed through patch 029**"
F_NEW = "**Baseline committed through patch 093**"

EDITS = [(A_OLD, A_NEW), (B_OLD, B_NEW), (C_OLD, C_NEW), (D_OLD, D_NEW), (F_OLD, F_NEW)]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    b = BAK / (F.name + ".pre094.bak")
    if mode == "--revert":
        if b.exists():
            shutil.copy2(b, F); print("\u2705 REVERTED: ROADMAP_V2.md from docs/.bak/")
        return
    src = F.read_text()
    for old, _ in EDITS:
        if src.count(old) != 1:
            print(f"\u274c ABORT (nothing written): matched {src.count(old)}x (expected 1): {old[:48]!r}")
            sys.exit(1)
    out = src
    for old, new in EDITS:
        out = out.replace(old, new, 1)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 5 anchors matched (1 each) - s3/s4/s8/s9 + baseline")
        return
    BAK.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, b)
    F.write_text(out)
    print("\u2705 APPLIED: ROADMAP_V2.md merged (5 anchors, .bak saved)")

main()
