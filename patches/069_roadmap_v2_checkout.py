#!/usr/bin/env python3
"""patch069 (checkout doc-merge): ROADMAP_V2 s4 baseline + s8 frontier + s9 debt + s3 stamp for 059-068; READ_FIRST s14 scroll scar. Anchored, .bak-guarded, dry-run-first, idempotent."""
import sys
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RM = ROOT / "docs/ROADMAP_V2.md"
RF = ROOT / "docs/READ_FIRST_CLAUDE.md"
BAK_RM = ROOT / "docs/.bak" / "ROADMAP_V2.md.pre069.bak"
BAK_RF = ROOT / "docs/.bak" / "READ_FIRST_CLAUDE.md.pre069.bak"

RM_EDITS = [
("s4_baseline",
 '''GET /api/autopilot/summaries (list_summaries).''',
 '''GET /api/autopilot/summaries (list_summaries).
- **Budget gauge + token honesty (SHIPPED 059-068):** `GET /api/llm/server/props` surfaces real n_ctx (stdlib, degrades when server down); ContextPanel budget gauge (used/n_ctx, single used-fill + threshold tick, readout `X tokens | compaction N | max n_ctx (P% of max)`, server-down note); evict/restore now `_refresh_active_context` (rebuild live _session_history + reset server-exact) so eviction reclaims tokens immediately with NO rebound; schema-aware estimate (counts ~2.5k TOOL_SCHEMAS floor -> estimate~=server_exact); live 5s header token counter; chat remount scroll restores after async /history (no top->bottom jump); Section open-state persisted.'''),

("s8_frontier",
 '''Remaining frontier -> n_ctx surfacing + budget gauge,''',
 '''SHIPPED 059-068: n_ctx surfacing (/server/props) + ContextPanel budget gauge + token-honesty (eviction liveness 060, schema-aware estimate 061, live counter 062) + chat-scroll restore-after-history 067 + Section persist 068. Remaining frontier -> autopilot-header gauge + compact-now button (POST /compact) + suspend (compute_suspend_floor) controls, ContextPanel bottom settings (compaction spinner + thousands toggle),'''),

("s9_debt",
 '''**New debt (checkout 055-057, LLM server panel):**''',
 '''**New debt (checkout 059-068, n_ctx gauge + scroll):**
- Server-down note flickers ~200ms on tab switch before /props resolves -> gate the note on a 'props fetched once' flag / keep last-known n_ctx.
- ContextPanel bottom settings owed: compaction-limit spin box + a 'tokens in thousands' toggle (6.3k vs 6324; header numbers eat space) - thousands-format scope owed (header only vs everywhere).
- 'compaction @ 24,000' label polish (add '@').
- autopilot-header gauge + 'compact now' button (POST /api/autopilot/compact -> maybe_compact_history) + tooltip - owed (next frontier).
- suspend compaction: compute_suspend_floor is comment-only; needs real floor + toggle + SUSPENDED badge + marker->hard-floor.
- threshold spin-box cross-panel live sync: AutopilotPanel loads inferenceOpts once at mount -> a localStorage write won't take effect live; needs a window event or backend setting.
- live input token counter ('user input' pinned row, debounced POST /count_tokens over the real tokenizer) - deferred.
- ContextPanel gauge: bar-title tooltip still says 'instructions X% chat Y%' (stale for single fill) - cosmetic.

**RESOLVED this session (059-068):** n_ctx surfaced (059); eviction token-rebound -> live refresh (060); estimate<->server_exact jump -> schema-aware (061); stale header counter + '~' + 'tokensens' (062); source-label =="exact" bug (063); chat remount scroll-jump (067); Section reset-on-remount (068).

**New debt (checkout 055-057, LLM server panel):**'''),

("s3_stamp",
 '''WRITTEN 030-031b (claim until Phase 2 patch 4 / eviction lands)''',
 '''WRITTEN 030-031b; eviction+gauge+token-honesty shipped 037-068 (doc LAGGING - eviction/gauge/n_ctx sections owed)'''),
]

RF_EDITS = [
("s14_scar",
 '''extends s4a to the frontend).''',
 '''extends s4a to the frontend).
- A scroll-restore that runs ON MOUNT restores into an EMPTY container - async content (chat /history) loads AFTER mount, so a saved scrollTop clamps to the top and the content-load then fires the smooth scroll. Restore only once content is present (messages.length>0). Probe the DOM lifecycle (mount/async-load order), do NOT re-patch the symptom - cost ~3 rounds (064/066 reverted -> 067).'''),
]

CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"


def apply_edits(path, edits):
    src = path.read_text()
    new = src
    for name, anchor, repl in edits:
        c = new.count(anchor)
        if c != 1:
            return None, f"{path.name}:{name} anchor count {c} != 1"
        new = new.replace(anchor, repl, 1)
    return new, None


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"

    if mode == "--revert":
        ok = []
        for bak, tgt in ((BAK_RM, RM), (BAK_RF, RF)):
            if bak.exists():
                tgt.write_text(bak.read_text())
                ok.append(tgt.name)
        print(f"{CHECK} REVERTED {ok}" if ok else f"{CROSS} ABORT: no backups")
        return

    rm_src = RM.read_text()
    if "SHIPPED 059-068" in rm_src:
        print(f"{CROSS} ABORT (nothing written): roadmap already updated (idempotent guard)")
        return

    rm_new, err = apply_edits(RM, RM_EDITS)
    if err:
        print(f"{CROSS} ABORT (nothing written): {err}")
        return
    rf_new, err = apply_edits(RF, RF_EDITS)
    if err:
        print(f"{CROSS} ABORT (nothing written): {err}")
        return

    if mode == "--dry-run":
        print(f"{GLASS} dry-run: ROADMAP 4 anchors + READ_FIRST 1 anchor all matched once")
        print(f"{CHECK} DRY RUN OK")
        return

    BAK_RM.parent.mkdir(parents=True, exist_ok=True)
    BAK_RM.write_text(rm_src)
    BAK_RF.write_text(RF.read_text())
    RM.write_text(rm_new)
    RF.write_text(rf_new)
    print(f"{CHECK} APPLIED: ROADMAP_V2 s3/s4/s8/s9 + READ_FIRST s14 updated for 059-068; backups in docs/.bak/")


if __name__ == "__main__":
    main()
