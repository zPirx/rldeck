#!/usr/bin/env python3
"""patch008 (checkout): log 006..007, roadmap s4 baseline + s9 debt, READ_FIRST s14 scar."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
CHK, X = "\u2713", "\u2717"

PATCHLOG = (
    '## 2026-06-13 - patches 006..007 (autopilot token counter - dev-center context port, step 1)\n'
    '\n'
    '### 006 - real token counter (tokenizer port) replaces chars//4\n'
    'ROOT:   estimate_tokens summed only message content//4 - ignored tool_calls + the chat template; no real tokenizer.\n'
    'FIX:    copied dev-center tokenizer.py into apps/rldeck/api/services/autopilot/context/; count_message made tolerant of OpenAI-dict messages; estimate_tokens counts via the tokenizer (Qwen3 vocab/calibrated), never-raises chars//4 fallback.\n'
    'ANCHOR: role = getattr(m, "role", "") ; the estimate_tokens chars//4 body.\n'
    'SMOKE:  count_text + dict-assistant count_message + AutopilotManager(None).estimate_tokens() headless, all >0.\n'
    'LESSON: a new file copied from a frozen reference is a cp + in-place edit, not an artifact rewrite - reuse the on-disk source.\n'
    '\n'
    '### 007 - server-exact prompt_tokens (include_usage)\n'
    'ROOT:   the llama.cpp adapter never requested/parsed usage, so the true prompt size (system + TOOL SCHEMAS + template) was invisible; the estimate undercounts ~3x.\n'
    'FIX:    adapter sends stream_options.include_usage + yields the trailing usage chunk; the SSE loop hands prompt_tokens to manager.record_prompt_tokens; estimate_tokens prefers server-exact, resets on clear/load.\n'
    'ANCHOR: "stream": True, ; yield delta ; the finish_reason block ; the estimate_tokens return block.\n'
    'SMOKE:  headless record_prompt_tokens flips source to server_exact then clear resets to estimate; live /context after a turn shows source server_exact.\n'
    'GOTCHA: a backgrounded restart races an immediate curl - empty body makes json.tool throw "Expecting value"; poll /api/train/status first.\n'
    'LESSON: server-exact shows the real per-turn floor is ~3.5k tok (estimate said ~1.2k) - 21 tool schemas + system prompt, invisible to the estimate. Compaction threshold (port patch 3) budgets off server-exact.\n'
    '\n'
    '### NOT done (deliberate)\n'
    '- agent_types + the spine (port patch 2) -> own session, ROADMAP s8 Phase 0/4.\n'
    '- stream_options guard for older llama.cpp builds -> only if one ever 400s (verified on qwen3.6-27B).\n'
    '\n'
)

EDITS = [
    ("patches/README_patches.md",
     '(`grep "^ROOT:"` / `^GOTCHA:` / `^LESSON:`). Newest batch on top. Format: READ_FIRST s11.\n\n',
     '(`grep "^ROOT:"` / `^GOTCHA:` / `^LESSON:`). Newest batch on top. Format: READ_FIRST s11.\n\n' + PATCHLOG),
    ("docs/ROADMAP_V1.md",
     '- **Tooling:** ruff + black configured (line 120), pre-commit hooks.\n',
     '- **Tooling:** ruff + black configured (line 120), pre-commit hooks.\n'
     '- **Autopilot token counter (ported from dev-center, 006/007):** real tokenizer in\n'
     '  `apps/rldeck/api/services/autopilot/context/tokenizer.py` + server-exact `prompt_tokens`\n'
     '  via adapter `include_usage`; `estimate_tokens` prefers the exact count. First step of the\n'
     '  context-management port (plan: `docs/dev_center_ref/AUTOPILOT_PORT_PLAN.md`).\n'),
    ("docs/ROADMAP_V1.md",
     '- `data/db/metadata.db.backup_*` rollbacks on disk - keep or sweep (user call).\n',
     '- `data/db/metadata.db.backup_*` rollbacks on disk - keep or sweep (user call).\n'
     '- **[BUG] autopilot delete path:** `execute_confirmed_action` calls `mm.delete_run`\n'
     '  (MetadataManager only defines `delete_training_run`) - the DEFAULT confirm-on delete\n'
     '  throws AttributeError. Fix when tools move to the registry (port patch 5) or sooner.\n'
     '- **[BUG] `training_runs.conflicts_json`:** `log_training_run` INSERTs the column but the\n'
     '  `CREATE TABLE` lacks it and no ALTER adds it - confirm on disk; sweep with the s2 markers.\n'
     '- **Autopilot guardrails partly inert:** the loop hardcodes `max_tool_rounds=10` (ignores the\n'
     '  guardrail); `require_confirmation_for_start/stop` + `max_consecutive_runs` enforced nowhere\n'
     '  - resolve by moving enforcement into the one gate (port patch 5).\n'
     '- **Tool schemas dominate autopilot context:** server-exact (007) shows the per-turn floor is\n'
     '  ~3.5k tok vs the ~1.2k estimate (21 TOOL_SCHEMAS + system prompt, invisible to the estimate).\n'
     '  Budget the compaction threshold (port patch 3) off server-exact.\n'),
    ("docs/READ_FIRST_CLAUDE.md",
     '- A SILENT mutation looks identical to a dropped one - every mutating command echoes\n'
     '  file + action + a countable fact (s1.3).\n',
     '- A SILENT mutation looks identical to a dropped one - every mutating command echoes\n'
     '  file + action + a countable fact (s1.3).\n'
     '- A backgrounded server restart races an immediate request - curl-before-ready returns an\n'
     '  empty body and json.tool throws "Expecting value". Poll the health URL\n'
     '  (`/api/train/status`) until it answers before hitting endpoints (s2.1 testing).\n'),
]

mode = "dry" if "--dry-run" in sys.argv else ("revert" if "--revert" in sys.argv else "apply")
files = {}
for path, old, new in EDITS:
    files.setdefault(path, []).append((old, new))

if mode == "revert":
    n = 0
    for path in files:
        b = BAK / (Path(path).name + ".pre008.bak")
        if b.exists():
            (ROOT / path).write_text(b.read_text(encoding="utf-8"), encoding="utf-8"); n += 1; print("  restored", path)
    print(CHK + " REVERTED (%d file(s))" % n); sys.exit(0)

BAK.mkdir(parents=True, exist_ok=True)
staged = {}
for path, edits in files.items():
    f = ROOT / path
    if not f.exists():
        print(X + " ABORT (nothing written): missing %s" % path); sys.exit(1)
    text = f.read_text(encoding="utf-8")
    for old, new in edits:
        c = text.count(old)
        if c != 1:
            print(X + " ABORT (nothing written): anchor in %s matched %d times (need 1)" % (path, c)); sys.exit(1)
        text = text.replace(old, new, 1)
    if path.endswith(".py"):
        try: ast.parse(text)
        except SyntaxError as e:
            print(X + " ABORT (nothing written): %s would not parse: %s" % (path, e)); sys.exit(1)
    staged[path] = text

if mode == "dry":
    for path in staged: print("  ok  %s (%d edit(s))" % (path, len(files[path])))
    print(CHK + " DRY RUN OK"); sys.exit(0)

for path, text in staged.items():
    f = ROOT / path
    (BAK / (Path(path).name + ".pre008.bak")).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    f.write_text(text, encoding="utf-8")
    print("  patched %s (.bak in docs/.bak/)" % path)
print(CHK + " APPLIED (README_patches 006..007 + ROADMAP s4/s9 + READ_FIRST s14 scar)")
