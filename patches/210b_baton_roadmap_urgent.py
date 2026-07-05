#!/usr/bin/env python3
"""210b: baton 025 - docs/ backup = crossing act #1; V3 s8 - 194 open question;
V3 s9 - hygiene-policy-learning banked. (210 aborted clean on a V2-era anchor.)"""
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
  roadmap bank - zero backup, single point of failure for BOTH apps).
  Then terminal.py:259 env fix + 45fd020 upstream review + CONTRACT SEAM
  (agentkern/contract/ goldens, both hosts) + lint.sh commit."""

OLD_R1 = """  compare_training_runs). Probe ai_client BEFORE patching (wrong shape =
  re-fork)."""
NEW_R1 = """  compare_training_runs). Probe ai_client BEFORE patching (wrong shape =
  re-fork). OPEN QUESTION the probe decides: sweeps read loop-internal state
  (live_tool_result_ids, mid-turn timing, _evict_refresh) - if loop-coupled
  rather than store-derivable, fall back to a thin
  AgentLoop-instance-as-service."""

OLD_R2 = """**Owed decisions (resolve at implementation):**"""
NEW_R2 = """**Banked idea (post-194):** HYGIENE POLICY LEARNING - fit thresholds from
the spine (restore-after-evict = regret signal, re-request-after-sweep,
whale-before-fold). The spine IS a supervised curation dataset; measurable
regret-rate improvement = a claim no other framework can formulate.
ContextHygiene(policy) is the seam.

**Owed decisions (resolve at implementation):**"""

def main():
    sb, sr = B.read_text(), R.read_text()
    counts = {"baton": sb.count(OLD_B), "r1": sr.count(OLD_R1), "r2": sr.count(OLD_R2)}
    print(f"anchors: {counts}")
    if any(v != 1 for v in counts.values()):
        print("\u274c ABORT (nothing written)"); sys.exit(1)
    if DRY:
        print("\U0001f50d DRY RUN OK"); return
    bak = ROOT / "docs/.bak"
    bak.mkdir(parents=True, exist_ok=True)
    shutil.copy2(B, bak / (B.name + ".pre210b.bak"))
    shutil.copy2(R, bak / (R.name + ".pre210b.bak"))
    B.write_text(sb.replace(OLD_B, NEW_B, 1))
    R.write_text(sr.replace(OLD_R1, NEW_R1, 1).replace(OLD_R2, NEW_R2, 1))
    print("\u2705 APPLIED patches/210b -> baton 025 + ROADMAP_V3 (s8 + s9)")

if __name__ == "__main__":
    main()
