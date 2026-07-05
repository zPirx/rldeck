#!/usr/bin/env python3
"""210: baton 025 + roadmap - craftwerk docs/ backup escalated to crossing item #1;
hygiene-policy-learning idea banked."""
import sys, shutil
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
B = ROOT / "docs/FOLLOWUP_025_hygiene-service-194.md"
R = ROOT / "docs/ROADMAP_V3.md"
DRY = "--dry-run" in sys.argv

OLD_B = """  (3) craftwerk crossing: terminal.py:259 env fix + 45fd020 upstream review
  + CONTRACT SEAM (agentkern/contract/ goldens, both hosts) + lint.sh commit
  + docs/ backup decision."""
NEW_B = """  (3) craftwerk crossing - FIRST ACT = docs/ BACKUP (gitignored folder now
  holds the SHARED deep model: context-mgmt Addendum 3, crossing checklist,
  roadmap bank - zero backup, single point of failure for BOTH apps; every
  session widens exposure). Then terminal.py:259 env fix + 45fd020 upstream
  review + CONTRACT SEAM (agentkern/contract/ goldens, both hosts) + lint.sh
  commit."""

OLD_R = """- 194 DESIGN RISK (unverified): sweeps are self.-bound AgentLoop methods"""
NEW_R = """- 194 OPEN QUESTION (probe decides): sweeps read loop-internal state
  (live_tool_result_ids, mid-turn timing, _evict_refresh) - if loop-coupled
  rather than store-derivable, the service design falls back to a thin
  AgentLoop-instance-as-service.
- HYGIENE POLICY LEARNING (banked idea, post-194): fit thresholds from the
  spine - restore-after-evict = regret signal, re-request-after-sweep,
  whale-before-fold. The spine IS a supervised curation dataset; measurable
  regret-rate improvement = a claim no other framework can formulate.
  ContextHygiene(policy) is the seam.
- 194 DESIGN RISK (unverified): sweeps are self.-bound AgentLoop methods"""

def main():
    sb, sr = B.read_text(), R.read_text()
    nb, nr = sb.count(OLD_B), sr.count(OLD_R)
    print(f"anchors: baton x{nb}, roadmap x{nr}")
    if nb != 1 or nr != 1:
        print("\u274c ABORT (nothing written)"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK"); return
    bak = ROOT / "docs/.bak"
    bak.mkdir(parents=True, exist_ok=True)
    shutil.copy2(B, bak / (B.name + ".pre210.bak"))
    shutil.copy2(R, bak / (R.name + ".pre210.bak"))
    B.write_text(sb.replace(OLD_B, NEW_B, 1))
    R.write_text(sr.replace(OLD_R, NEW_R, 1))
    print("\u2705 APPLIED patches/210 -> baton 025 + ROADMAP_V3 s9")

if __name__ == "__main__":
    main()
