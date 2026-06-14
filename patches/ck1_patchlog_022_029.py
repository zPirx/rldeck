#!/usr/bin/env python3
"""Checkout: append the 022-029 block to patches/README_patches.md (s11 format)."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TGT  = ROOT/"patches/README_patches.md"
BAK  = ROOT/"docs/.bak/README_patches.md.preck1.bak"
CHK="\u2713"; DRY="--dry-run" in sys.argv; REV="--revert" in sys.argv
def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)
if REV:
    if not BAK.exists(): abort("no .bak"); 
    TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
    print("REVERTED - README_patches.md from .bak"); sys.exit(0)
BLOCK = '''

## 2026-06-14 - patches 022-029 (autopilot spine -> durable sessions, restore, UI)

### 022 - GET /api/autopilot/history
ROOT:   panel held chat in React state only, no history endpoint -> lost on refresh.
FIX:    added GET /api/autopilot/history -> get_manager().get_history().
ANCHOR: @router.get("/context")
SMOKE:  curl /api/autopilot/history returns the conversation.

### 023 - restore chat on mount (SUPERSEDED by 029)
ROOT:   panel never fetched history on mount.
FIX:    mount useEffect fetches /history -> Message[] (text only).
ANCHOR: useEffect(() => { loadSessionList(); }, [loadSessionList]);
GOTCHA: text-only; tool frames not rebuilt -> fixed in 029.

### 024 - Option 1: spine-backed save/load
ROOT:   two parallel session systems (JSON blob vs spine).
FIX:    history.rename_session (re-key events); manager.save_current_session_as;
        /session{,/save,/load} -> spine; old JSON methods export-only.
ANCHOR: def list_sessions(): / save_session call / load_session call.
SMOKE:  headless: append -> save_current_session_as('exp-A') -> list_sessions()==['exp-A'].
LESSON: unify duplicate persistence at the ROUTE edge to avoid touching unknown bodies.

### 025 - settings persistence + Reset
ROOT:   inferenceOpts (incl input_rows) in React state only -> reset on reload.
FIX:    localStorage init + persist effect (mirrors soundSettings); DEFAULT_INFERENCE
        + Reset button in the settings header.
ANCHOR: function AutopilotPanelBase / inferenceOpts useState / sound persist effect /
        ap-inference-header block.

### 026 - autopilot always-on
ROOT:   the enable/disable toggle was unneeded.
FIX:    enabled default true; removed the toggle button.
ANCHOR: const [enabled, setEnabled] = useState(false); / the toggle button block.
GOTCHA: handleToggleEnabled now dead (ROADMAP s9 debt).

### 027 - borderless bubbles + settings unfold upward
ROOT:   white frames on bubbles; settings header drifted up on open.
FIX:    removed .ap-msg-bubble border + --user border-color; .ap-inference-panel
        column-reverse so the header pins to the bottom.
ANCHOR: bubble border line / --user background line / .ap-inference-panel rule.

### 028 - SUPERSEDED (reverted, file swept)
ROOT:   misdiagnosed the expand "pop" as needing autoscroll removal.
FIX:    none (reverted) -> 029.
LESSON: a UI bug that fails once means the assembled view lied - read the render path
        + CSS before re-patching (probe-first applies to frontend).

### 029 - restore tool frames + expand-into-view + scoped autoscroll
ROOT:   restore dropped tool frames; autoscroll fired on every messages change (the
        real cause of the expand "pop"); removing it hid expanded content.
FIX:    mount restore rebuilds ToolCallFrame from stored tool_calls + tool_result;
        MessageBubble scrolls a frame into view (block:nearest) on expand; autoscroll
        deps -> [messages.length, lastMsgLen, streaming].
ANCHOR: the 023 mount block / the [messages] autoscroll effect / MessageBubble open /
        the ap-msg--tool div.
SMOKE:  DB roles {assistant:14, tool_result:4, user:11}; refresh shows frames; expand
        scrolls in place; new message scrolls to bottom.
LESSON: global autoscroll for new/streaming, per-element scroll for in-place reveals.

### NOT done (deliberate)
- session_start.sh V1->V2 ref-sweep -> owed (needs the script source).
- context-spine completion (compaction/eviction) -> ROADMAP V2 Phase 2 (frontier).
'''
src = TGT.read_text(encoding="utf-8")
if "patches 022-029" in src: abort("already appended")
new = src.rstrip("\n") + "\n" + BLOCK
if DRY:
    print("would append the 022-029 block (%d lines) to README_patches.md" % BLOCK.count(chr(10)))
    print(CHK + " DRY RUN OK"); sys.exit(0)
BAK.parent.mkdir(parents=True, exist_ok=True)
BAK.write_text(src, encoding="utf-8")
TGT.write_text(new, encoding="utf-8")
print("APPENDED - README_patches.md: 022-029 block (%d lines)" % BLOCK.count(chr(10)))
