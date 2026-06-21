#!/usr/bin/env python3
"""147 (checkout): roadmap s9 debt + s8 shipped note + s3 ledger bump; READ_FIRST s14 scars (OOM-is-VRAM, reboot-fetch-race)."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RM = ROOT / "docs" / "ROADMAP_V2.md"
RF = ROOT / "docs" / "READ_FIRST_CLAUDE.md"
BAK_DIR = ROOT / "docs" / ".bak"
CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(m):
    print(f"{CROSS} ABORT (nothing written): {m}")
    sys.exit(1)

BRM = BAK_DIR / "ROADMAP_V2.md.pre147.bak"
BRF = BAK_DIR / "READ_FIRST_CLAUDE.md.pre147.bak"
if REV:
    n = 0
    for bak, tgt in ((BRM, RM), (BRF, RF)):
        if bak.exists():
            shutil.copy2(bak, tgt); n += 1
    print(f"{CHECK} REVERTED {n} file(s)" if n else f"{CROSS} no .bak")
    sys.exit(0 if n else 1)

rm = RM.read_text(encoding="utf-8")
rf = RF.read_text(encoding="utf-8")
if "checkout 136-146" in rm:
    abort("roadmap already updated")

# s9 debt insert
A_S9 = "## 9. LOOSE ENDS (live debt)"
if rm.count(A_S9) != 1: abort("s9 anchor")
S9 = A_S9 + '''

**New debt (checkout 136-146, budget guard + OOM + UX):**
- n_ctx is NOT the OOM limit: the LLM server OOMs on VRAM (~33k) far below n_ctx (65536) - vision mmproj + MTP draft + ctx-checkpoints on a 24GB card. hard_context_floor (137/142) is EMPIRICAL; a compute_suspend_floor as an n_ctx fraction would never fire - do NOT build it that way. Lower llama.cpp --ctx-checkpoints / keep vision off to raise the floor.
- hard_context_floor default 28000 vs user compact_threshold 37000 is inverted AND 37000 is above the cliff - order compact_threshold <= hard_floor <= VRAM cliff; consider a UI warning when compact_threshold > hard_floor.
- 137 recent-whale-cant-fold edge: if the unfoldable recent window alone exceeds the floor the forced fold can't reclaim; 136 (8k recent cap) covers the common case; a recent-whale EVICT fallback is owed.
- proactive-seam PUSH proposal (frontier item 2) needs a push channel into the chat (Phase 5) - feed_event is passive (appends _event_log, nothing consumes it).
- dead duplicate components/RunGallery.tsx (785L, NOT imported; workshop/RunGallery.tsx is live) - sweep.
- LLMServerTab apLogRows/apLogFont state + usePersistentState import unused after 139 - sweep.
- 146 resolved_config keys assume field names (ruleset_settings, agent.perception[].type) - verify vs a real run_config_resolved.json (alias ruleset_params); conditional chips silently omit on a wrong key.

RESOLVED this checkout (136-146): the autopilot OOM (root-caused to VRAM, not code; no-vision preset + dev-center GPU contention); reboot-reset of usePersistentState values (138); settings-panel layout (139-142); run-gallery detail overlap + tags (143-146).
'''
rm = rm.replace(A_S9, S9, 1)

# s8 Phase 2 shipped note
A_S8 = "### Phase 2 - Context spine: EVICTION half (FRONTIER)"
if rm.count(A_S8) != 1: abort("s8 anchor")
S8 = A_S8 + '''
**[136-146 SHIPPED: 136 turn-end size cap (evict non-ephemeral tool whales >8k, reversible, pinned-safe); 137 pre-call HARD-FLOOR guard (force+keep-from-bypass above hard_context_floor) = the practical compute_suspend_floor (n_ctx is NOT the limit; VRAM cliff ~33k is); 142 hard_context_floor as a setting+slider. Proactive-seam PUSH proposal DEFERRED to Phase 5 (no push channel). Remaining tail unchanged: bubble kebab + evicted/folded labeling + dup-cleanup.]**'''
rm = rm.replace(A_S8, S8, 1)

# s3 ledger bump
A_S3 = "budget-tool (126/129/134) sections owed)"
if rm.count(A_S3) != 1: abort("s3 anchor")
rm = rm.replace(A_S3, "budget-tool (126/129/134) + size-cap/hard-floor (136/137/142) sections owed)", 1)

# READ_FIRST s14 scars
A_RF = "Grep `def __init__` before writing `Cls()` in a smoke."
if rf.count(A_RF) != 1: abort("readfirst scar anchor")
RFNEW = A_RF + '''

- A crash/OOM in a GPU service is a VRAM-BUDGET question first - run `nvidia-smi --query-compute-apps` (per-process) before blaming code or the last patch. Another GPU app (dev-center QtWebEngine) or a vision/MTP/ctx-checkpoint-heavy model on a 24GB card starves the LLM server; the OOM point (~33k) is far below the model's n_ctx (65536). 'What changed' was the launch config, not patch 136 (cost ~10 rounds).
- Reset-on-reboot-but-not-on-refresh for hook-backed settings is a load-time FETCH RACE: the frontend can come up before uvicorn serves /api/settings, and a catch that sets loaded=true with an empty cache pins every key to its default for the session. Retry the failed load (bounded); never lock empty defaults. (Distinct from the older browser-clear cause - probe which.)'''
rf = rf.replace(A_RF, RFNEW, 1)

if DRY:
    print(f"{GLASS} DRY RUN OK - roadmap s9/s8/s3 + READ_FIRST s14 (2 scars); 4 anchors matched 1x")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(RM, BRM); shutil.copy2(RF, BRF)
RM.write_text(rm, encoding="utf-8"); RF.write_text(rf, encoding="utf-8")
print(f"{CHECK} APPLIED: ROADMAP s9/s8/s3 updated + READ_FIRST 2 scars added (.bak x2)")
