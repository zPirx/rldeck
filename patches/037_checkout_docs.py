#!/usr/bin/env python3
"""checkout 030-036: merge-patch ROADMAP_V2.md (s3 row WRITTEN, banner, s8 Phase 2
-> eviction frontier, s4 baseline, s9 new debt) + READ_FIRST s14 scars. Doc merge:
skip-on-miss (report, don't abort) so clean edits land. --dry-run/--apply/--revert."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
CHECK = "\u2705"; GLASS = "\U0001f50d"; CROSS = "\u274c"; WARN = "\u26a0"
RM = ROOT / "docs/ROADMAP_V2.md"
RF = ROOT / "docs/READ_FIRST_CLAUDE.md"

S8_OLD = (
    "### Phase 2 - Context spine completion (FRONTIER)\n"
    "`AUTOPILOT_PORT_PLAN.md` patches 3-4, = EI step A.\n"
    "- Patch 3: port `store_compaction` (load_active_context, compact_messages,\n"
    "  find_cut_point); async summarizer; pre-call compaction off the real counter; the\n"
    "  folded-reload (heal orphaned tool_call/result pairs).\n"
    "- Patch 4: manifest + evict/restore/drop; register `context_manifest` / `drop_turns`\n"
    "  / `evict_context` as **agent tools** (context hygiene, 0.7) and the inspector-panel\n"
    "  backend.\n"
    "Verify: long sessions fold; reload reconstructs the folded view; manifest reconciles\n"
    "to the counter; evict reclaims, restore returns bytes verbatim.\n"
)
S8_NEW = (
    "### Phase 2 - Context spine: EVICTION half (FRONTIER)\n"
    "Compaction SHIPPED (030-031b): `find_cut_point` + the `load_active_context`\n"
    "assembler (528/530 heal) + `compact_messages` (segmented, injected async summarizer)\n"
    "+ `maybe_compact_history` pre-call trigger off a soft `compact_threshold` (n_ctx not\n"
    "surfaced -> hard-aware `compute_suspend_floor` deferred, s9). Autopilot UI shipped\n"
    "(033-036): threshold slider, system/welcome messages, shared-buffer server-log strip.\n"
    "(`AUTOPILOT_PORT_PLAN.md` is referenced but MISSING on disk - s9.)\n"
    "- REMAINING: manifest + evict/restore/drop; register `context_manifest` / `drop_turns`\n"
    "  / `evict_context` as **agent tools** (context hygiene, 0.7) + the inspector-panel\n"
    "  backend. Eviction = in_context=2 + stub (load_active_context already honors it);\n"
    "  restore returns bytes verbatim; unstub `active_restore_ceiling`.\n"
    "Verify: evict reclaims, restore returns bytes verbatim, manifest reconciles to the counter.\n"
)
S9_BLOCK = (
    "**New debt (checkout 030-036):**\n"
    "- `docs/dev_center_ref/AUTOPILOT_PORT_PLAN.md` is MISSING on disk yet referenced by\n"
    "  the header + s8 (Phases 2/4/5/6) - recreate it or drop the references.\n"
    "- Compaction trigger uses a soft `compact_threshold` (24000); n_ctx is not surfaced\n"
    "  in the autopilot layer, so `compute_suspend_floor` is deferred. Surface n_ctx, switch.\n"
    "- Guardrails (confirm delete/start/stop/edit) -> a `pending approvals` panel + in-chat\n"
    "  confirm dialogs = Phase 4 (one gate + ToolRegistry + propose-to-staging) + Phase 6\n"
    "  (approvals on `pending_diffs`). Keep current gates until the replacement lands (0.3/0.4).\n"
    "- `chat_turns.token_count` is never populated -> token display is in-memory server-exact\n"
    "  only (post-completion); no pre-send estimate shown.\n"
    "- Compaction system message is generic; enrich with N->M token counts.\n"
    "- Dead `handleToggleEnabled` (always-on 026) + orphan `// Poll log lines when running`\n"
    "  comment in LLMServerTab (036 anchor tradeoff) - sweep both.\n\n"
)
RF_SCARS = (
    "- State-mutating smokes must run against an ISOLATED db (RLDECK_PROJECT_ROOT=tmp or a\n"
    "  throwaway session id), never the live store - global seq + resume-most-recent let a\n"
    "  leftover test session hijack the live agent (the \"29,972\" ghost, patch 032).\n"
    "- A patch script importing `apps`/`src` needs `sys.path.insert(0, str(ROOT))` -\n"
    "  `python patches/NN.py` puts patches/ (not repo root) on sys.path, unlike `python -c`\n"
    "  from root (patch 032 crash).\n\n"
)

# (path, anchor, replacement, marker)
EDITS = [
    (RM, "**Baseline committed through patch 021**", "**Baseline committed through patch 029**",
     "Baseline committed through patch 029"),
    (RM, "compaction + eviction + context tools", "eviction + manifest + inspector; compaction shipped 030-031b",
     "eviction + manifest + inspector; compaction shipped"),
    (RM, "owed (extends experiment-intelligence; write from the Phase 2 port)",
     "WRITTEN 030-031b (claim until Phase 2 patch 4 / eviction lands)",
     "WRITTEN 030-031b (claim until Phase 2 patch 4"),
    (RM, S8_OLD, S8_NEW, "Context spine: EVICTION half (FRONTIER)"),
    (RM, "**Autopilot product (pre-existing + this session):**",
     "**Autopilot product (pre-existing + this session):**\n"
     "- **Context compaction spine (SHIPPED 030-031b):** find_cut_point + load_active_context\n"
     "  assembler + compact_messages + maybe_compact_history pre-call trigger; autopilot UI\n"
     "  033-036 (threshold slider, system/welcome msgs, shared server-log strip, NumSpin).",
     "Context compaction spine (SHIPPED 030-031b)"),
    (RM, "**New debt (V2, this session):**", S9_BLOCK + "**New debt (V2, this session):**",
     "New debt (checkout 030-036)"),
    (RF, "## 15. Addendum", RF_SCARS + "## 15. Addendum", "29,972"),
]


def main():
    mode = "dry" if "--dry-run" in sys.argv else ("revert" if "--revert" in sys.argv else "apply")
    paths = []
    for p, *_ in EDITS:
        if p not in paths: paths.append(p)
    if mode == "revert":
        n = 0
        for p in paths:
            bak = BAK / (p.name + ".pre037.bak")
            if bak.exists():
                p.write_text(bak.read_text()); print(f"   {p.name} <- {bak.name}"); n += 1
        print(f"{CHECK} REVERTED ({n} file(s))"); return
    srcs = {p: p.read_text() for p in paths}
    news = dict(srcs); applied = []; missed = []
    for path, anchor, repl, marker in EDITS:
        cur = news[path]
        if marker in cur:
            applied.append((path.name, "skip(present)", marker)); continue
        c = cur.count(anchor)
        if c != 1:
            missed.append((path.name, marker, c)); continue
        news[path] = cur.replace(anchor, repl, 1)
        applied.append((path.name, "edit", marker))
    changed = [p for p in paths if news[p] != srcs[p]]
    for a in applied: print(f"   {a[0]}: {a[1]} :: {a[2]}")
    for m in missed: print(f"   {WARN} MISS {m[0]} :: {m[1]} (anchor count={m[2]})")
    if mode == "dry":
        print(f"{GLASS} DRY RUN OK ({len(changed)} file(s) change, {len(missed)} miss)"); return
    if changed:
        BAK.mkdir(parents=True, exist_ok=True)
        for p in changed:
            (BAK / (p.name + ".pre037.bak")).write_text(srcs[p]); p.write_text(news[p])
    glyph = CHECK if not missed else WARN
    print(f"{glyph} APPLIED ({len(changed)} file(s); {len(missed)} miss; .bak in docs/.bak/)")


if __name__ == "__main__":
    main()
