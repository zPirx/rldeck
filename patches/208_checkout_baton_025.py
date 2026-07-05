#!/usr/bin/env python3
"""208: checkout - retire baton 024 -> legacy, write FOLLOWUP_025."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
OLD = ROOT / "docs/FOLLOWUP_024_h4-landed-hygiene-owed.md"
NEW = ROOT / "docs/FOLLOWUP_025_hygiene-service-194.md"
LEG = ROOT / "docs/legacy/followups/FOLLOWUP_024_h4-landed-hygiene-owed.md"
DRY = "--dry-run" in sys.argv

BODY = """## CHECKOUT 196-208 - 2026-07-05 - agentkern verified; V3; 194 NEXT
rldeck followup:
FOLLOWUP_ID: 025_hygiene-service-194   PREV: 024_h4-landed-hygiene-owed
BATON IS A CLAIM. Run ./session_start.sh (s11) FIRST - IN A REAL TERMINAL
(pause() eats heredoc stdin). s11 contradicts this -> s11 WINS.

STATUS:    196 session_start asserts -> agentkern (6x OK invoke-verified).
  LIVE TURN VERIFIED seq 232-235 (dispatch -> save_turns -> role tool_result
  -> render; role-string risk RETIRED). 197/202 roadmap banked; 198 lint out
  of ritual (-> lint.sh, both repos); 199 READ_FIRST rename; 200 start/stop.sh;
  201/201b dry-run-gate rule (both repos); 203 sota-methods.md; 204
  context-mgmt H4 note; 205/206 ROADMAP V3 (845->350, V2 frozen); 207 EI
  Addendum A (analysis depth).
FRONTIER:  (1) 194 HYGIENE SERVICE - sweeps OFF since 192, whales accreting
  (seq 234 standing). Design = ContextHygiene service IN AGENTKERN
  (loop-independent sweep/cap/dedup + hygiene_report bus event); rldeck SSE
  loop = first consumer; EPHEMERAL set += run tools. PROBE ai_client 529-612
  FIRST (self.-bound methods; wrong shape = re-fork). Cross-repo patch.
  (2) 195 registry adoption (TOOL_SCHEMAS delete, propose-staging verify).
  (3) craftwerk crossing: terminal.py:259 env fix + 45fd020 upstream review
  + CONTRACT SEAM (agentkern/contract/ goldens, both hosts) + lint.sh commit
  + docs/ backup decision.
DECISIONS OWED: TITLE prompt + async summarizer (upstream vs accept);
  crowd-eye .craftwerk sweep -> delete legacy fallback (config.py:252,
  scanner.py:22); ~/.config/dev_center rm; rldeck dev-center-legacy retire
  session; single-source concepts (blocked on craftwerk docs backup).
START:     ./session_start.sh (real terminal) -> expect V3 + agentkern OK
GREPS TO PROPOSE:
  grep -n "def _sweep_ephemeral_results\\|def _cap_oversized\\|EPHEMERAL_TOOLS" ~/Progs/craftwerk/agentkern/ai_client.py
  grep -n "append_message" apps/rldeck/api/services/autopilot_manager.py | head
CONCEPTS TO GREP: sota-methods.md (s5 = the 194 design), context-management.md
  (H4 note), experiment-intelligence.md Addendum A (when Phase 3 opens)
PATCH-LOG RANGE: README_patches 196-208 (entries owed at next checkout if thin)
PRESET (<=4 files):
  apps/rldeck/api/services/autopilot_manager.py,
  ~/Progs/craftwerk/agentkern/ai_client.py, docs/ROADMAP_V3.md,
  docs/FOLLOWUP_025_hygiene-service-194.md
DO-NOT:
  - Long agent sessions before 194 (whale risk).
  - Upstream shape changes without consumer grep in BOTH trees (-e scar).
  - Standalone DB probes without AGENTKERN_DB_PATH + rldeck_gpu env.
  - Touch craftwerk docs/ expecting commits (gitignored).
ACTED ON USER_TODO: none
"""

def main():
    if not OLD.exists() or NEW.exists() or LEG.exists():
        print("\u274c ABORT: baton state unexpected"); sys.exit(1)
    if DRY:
        print(f"\U0001f50d DRY RUN OK - retire 024 -> legacy, write 025 ({len(BODY.splitlines())} lines)"); return
    shutil.move(str(OLD), str(LEG))
    NEW.write_text(BODY)
    print("\u2705 APPLIED patches/208: baton 024 -> legacy, FOLLOWUP_025 written")

if __name__ == "__main__":
    main()
