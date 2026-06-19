#!/usr/bin/env python3
"""patch 102 (checkout): ROADMAP s9 settings-persistence + restructure debt; READ_FIRST s14 comment-grep scar."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK_DIR = ROOT / "docs/.bak"

ROADMAP = "docs/ROADMAP_V2.md"
READFIRST = "docs/READ_FIRST_CLAUDE.md"

EDITS = [
  (ROADMAP,
'''**New debt (checkout 085-093, pin/recall/keep-from + panel UI):**''',
'''**New debt (checkout 095-101, settings persistence -> server + chat-panel visual restructure):**
- Settings persistence DONE: all panel settings (llm model, serverlog rows/font, inference incl. input_rows + thinking, startup_layout/fav, delete_on_interrupt) now persist server-side in data/user_config/settings.json via /api/settings; the rldeck_settings_v1 localStorage shadow is RETIRED. usePersistentState is now server-backed (module cache, load-gate, debounced full-blob read-modify-write PUT). See README_patches 095-101.
- usePersistentState reads a persisted blob AS-IS (no merge with initialValue) -> a field added later to a flat blob (e.g. chat_font_size into rldeck_ap_inference) reads undefined on an already-saved blob; add a hook-merge guard ({...initialValue, ...loaded} for object values). Did not bite this session (user blob predated the field).
- ContextPanel cm_sec_open_* / cm_resize_* still use direct localStorage (not the hook) -> migrate in the restructure.
- rldeck_ap_sound localStorage duplicates the server sound_* block -> consolidate.
- 095 seeded NESTED autopilot_inference/ui/clipboard groups, but the hook stores FLAT keys (rldeck_ap_inference, rldeck_serverlog_*, rldeck_llm_model); the nested groups sit unused -> reconcile (drop nested or re-split) when the UI section lands.
- data/user_config/dev_center/ (rldeck_settings.json: window/sash/tree-state/conda) is a FROZEN dev-center Qt-tool config orphan, read by NO rldeck code -> sweep (mv to docs/dev_center_ref/ or rm; gitignored).
- "Behavior" container removal (user-requested) PARKED: the string "Behavior" does not exist anywhere in frontend/src -> needs the user to point at the actual element before removal.

**Restructure frontier (user-directed, this session) - chat panel + settings panel:**
- DONE: clipboard relabel; app-wide small slider knobs; compaction font hardcode removed; Chat Font control (chat_font_size, scales bubbles + compaction via .ap-conversation, default 10).
- NEXT: UI section (move Input Rows out of the inference slider array + pull serverlog rows/font controls over from LLMServerTab, all server-backed); guardrails into a foldable container; LLM endpoint URL -> LLM server panel; clipboard "saved chats" review + "Save" -> "Name session"; header session-name (click-rename via rename_session) + a session-manager (new/load/save/delete) behind a header entry (modal first, tab only if it earns it); mode dropdown (Talk/Agent live now, Plan = Phase 4 gate) replacing clear-conversation; Identity section (user_id + future app name); rename "Application and hardware" -> "Hardware".
- DECISION (constitution clarify, 0.1): runs stay GLOBALLY owned; the run gallery is NOT session-scoped. Session<->run binding stays the optional Phase-6 bound_run_id/bound_preset ("default context, not a wall"); declutter = a gallery FILTER over binding/game/run_group, never session ownership. New-session != new-game (conversation lifecycle decoupled from experiment lifecycle).

**New debt (checkout 085-093, pin/recall/keep-from + panel UI):**'''),

  (READFIRST,
'''## 15. Addendum''',
'''- A verify grep that matches a COMMENT or doc line lies exactly like an assembled view - the 097 smoke grepped
  the bare word "localStorage" and matched the hook's own comment ("replaces the old localStorage impl") ->
  false "still present". Grep the CALL/symbol (e.g. localStorage\\.(get|set)Item), not the bare word.

## 15. Addendum'''),
]

def build():
    file_src = {}
    for rel, old, new in EDITS:
        cur = file_src.get(rel)
        if cur is None:
            cur = (ROOT / rel).read_text(encoding="utf-8")
        if old not in cur:
            return None, "%s: anchor not found (already patched or drift)" % Path(rel).name
        if cur.count(old) != 1:
            return None, "%s: anchor matched %d times (expected 1)" % (Path(rel).name, cur.count(old))
        file_src[rel] = cur.replace(old, new, 1)
    return file_src, None

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"

    if mode == "--revert":
        done = []
        for rel in {e[0] for e in EDITS}:
            b = BAK_DIR / (Path(rel).name + ".pre102.bak")
            if b.exists():
                shutil.copy2(b, ROOT / rel); done.append(Path(rel).name)
        print(("✅ REVERTED: " + ", ".join(done)) if done else "❌ ABORT (nothing written): no .bak found")
        return

    file_src, err = build()
    if err:
        print("❌ ABORT (nothing written): " + err)
        return

    if mode == "--dry-run":
        print("🔍 2 anchors matched 1x | ROADMAP_V2.md (s9 debt block), READ_FIRST_CLAUDE.md (s14 scar)")
        print("🔍 ✅ DRY RUN OK")
        return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    for rel in file_src:
        shutil.copy2(ROOT / rel, BAK_DIR / (Path(rel).name + ".pre102.bak"))
        (ROOT / rel).write_text(file_src[rel], encoding="utf-8")
    print("✅ APPLIED: ROADMAP s9 + READ_FIRST s14 updated (%d files)" % len(file_src))

if __name__ == "__main__":
    main()
