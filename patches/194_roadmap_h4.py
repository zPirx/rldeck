#!/usr/bin/env python3
"""194: ROADMAP s4/s8/s9 - H4 swap shipped; Phase 4 reframed onto agentkern."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "docs/ROADMAP_V2.md"
DRY = "--dry-run" in sys.argv
BAK = ROOT / "docs/.bak/ROADMAP_V2.md.pre194.bak"
if "--revert" in sys.argv:
    shutil.copy(BAK, F); print("REVERTED"); sys.exit(0)
src = F.read_text()
A1 = "**Autopilot spine (SHIPPED 020-024, in tree):**"
I1 = """**agentkern adoption (SHIPPED 192-193, H4):** fork core DELETED; host depends on
editable-installed agentkern (~/Progs/craftwerk/agentkern, deps=[]). Imports on
agentkern.store_*/session_store/tokenizer/compaction/agent_types; codec relocated
to services/autopilot_codec.py; compact = sync agentkern.ai_client.compact_messages
(to_thread); AGENTKERN_DB_PATH seam in main.py -> data/db/autopilot_store.db
(schema both v31, no migration). Upstreamed to agentkern: set_pinned, named
sessions (rename/list), UI reads (list_summaries/history_ui/read_turns),
db-path override.

"""
A2 = "### Phase 4 - One gate + security + tool/skill registry (the safety gate for autonomy)"
I2 = """### Phase 4 - One gate + security + tool/skill registry (the safety gate for autonomy)
**[REFRAMED 192-193: adopt agentkern's registry, NOT port tool_registry.py. Fork
deleted; remaining Phase-4 work: (a) hygiene service - sweeps/size-cap OFF since
192, restore via an AgentLoop instance (EPHEMERAL set extended with rldeck run
tools); (b) adopt ToolRegistry + delete TOOL_SCHEMAS/llm_tool_generator; (c)
verify propose-staging closes the update_system_prompt hole; (d) inherit the
replay harness (H4 step 5).]**
"""
A3 = "## 9. LOOSE ENDS (live debt)"
I3 = """## 9. LOOSE ENDS (live debt)

**New (checkout 192-193, H4 swap):**
- SWEEPS OFF: ephemeral/size-cap/keep-from purged (192), agentkern versions not yet wired (194 hygiene service) - context hygiene degraded until then.
- TITLE prompt (081) + async injected summarizer lost (agentkern compact is sync, no TITLE) - upstream items.
- session_start.sh asserts fork files (autopilot/store/*, codec, history) - update its KEY FILES + import asserts to agentkern.
- .craftwerk/session_store.db stray (pre-restart server) - sweep file only, NEVER the .craftwerk/ folder (live craftwerk project config).
- stray 'default' session (2 turns) in the store - harmless, append-only.
- craftwerk terminal env bug (cross-repo note): terminal.py:259 writes bare env name as command -> 'rldeck_gpu: command not found'; fix = wrap conda envs as 'source conda.sh && conda activate <n>' - craftwerk-side patch owed.
- update_system_prompt hole STILL OPEN until 195.
"""
checks = [(a, src.count(a) == 1) for a in (A1, A2, A3)]
for a, ok in checks:
    print(("  OK  " if ok else "  X   ") + a[:50])
if not all(ok for _, ok in checks):
    print("ABORT (nothing written): anchor mismatch"); sys.exit(1)
out = src.replace(A1, I1 + A1).replace(A2, I2, 1).replace(A3, I3, 1)
if DRY:
    print("DRY RUN OK  \U0001F50D\u2705"); sys.exit(0)
BAK.parent.mkdir(exist_ok=True)
shutil.copy(F, BAK)
F.write_text(out)
print(f"WROTE docs/ROADMAP_V2.md (+{len(out.splitlines())-len(src.splitlines())} lines)")
print("APPLIED  \u2705")
