#!/usr/bin/env python3
"""patch058 (checkout 055-057): ROADMAP s9 new-debt block + READ_FIRST s14 scars.
Doc merge-patch, anchor-based, .bak-guarded, idempotent."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAKDIR = ROOT / "docs" / ".bak"
RM = ROOT / "docs/ROADMAP_V2.md"
RF = ROOT / "docs/READ_FIRST_CLAUDE.md"

ROADMAP_OLD = "**New debt (checkout 052-053):**"
ROADMAP_NEW = (
"**New debt (checkout 055-057, LLM server panel):**\n"
"- Start was dead: startServer/stopServer called `setLogLines`, but `useServerLog()`\n"
"  returns `[logLines, clearLog]` (no setter) -> ReferenceError aborted the handler\n"
"  before `fetch`. FIXED 057 (5 dead calls removed). The `[system]` status lines\n"
"  (Launching/Started/error/Stopped) no longer surface -> add an append path to\n"
"  `useServerLog` if wanted.\n"
"- `serverState` never leaves `starting` on a failed/thrown click (button wedges\n"
"  greyed ~60s; failed bind shows `unreachable` not `stopped`) - harden the poll\n"
"  (LLMServerTab ~360-376).\n"
"- Orphan lockout: an externally-started llama-server -> `/status` `running+orphaned`\n"
"  -> Start disabled + empty panel log (orphan stdout never piped). `/server/start`\n"
"  should kill+respawn (own stdout) + panel reads `orphaned`. (055 attempted this,\n"
"  reverted - was NOT the bug; revisit as polish.)\n"
"- `/server/logs` is a destructive incremental read (advances `log_read_index`) -\n"
"  correct for the polling pane, but a manual `curl` races it to empty; noted to\n"
"  avoid re-diagnosis.\n"
"- patches 055 (orphan-takeover) + 056 (dup const) reverted + removed; only 057 landed.\n\n"
"**New debt (checkout 052-053):**")

RF_OLD = "## 15. Addendum"
RF_NEW = (
"- A backend probe that SUCCEEDS does not exonerate a UI action - when the user says\n"
"  a BUTTON/panel fails, reproduce THAT path (browser Console + Network), not an\n"
"  equivalent `curl`. An identical `/server/start` working via curl masked a frontend\n"
"  ReferenceError (`setLogLines` undefined; `useServerLog` exposes no setter) that\n"
"  aborted the handler before `fetch` - cost ~8 rounds (055-057). Browser console\n"
"  FIRST for any 'the panel does X' report.\n"
"- Grep a symbol's declaration before ADDING one - guessing the missing setter's name\n"
"  made a duplicate-`const` build break (patch 056). 'Is X defined / what is it called'\n"
"  is a grep, not a guess (extends s4a to the frontend).\n\n"
"## 15. Addendum")

EDITS = [(RM, ROADMAP_OLD, ROADMAP_NEW), (RF, RF_OLD, RF_NEW)]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    BAKDIR.mkdir(parents=True, exist_ok=True)
    if mode == "--revert":
        n = 0
        for path in {e[0] for e in EDITS}:
            bak = BAKDIR / (path.name + ".pre058.bak")
            if bak.exists():
                shutil.copy2(bak, path); n += 1; print("  restored", path.name)
        print("\u2705 REVERTED (%d files)" % n); return
    new = {}
    for path in {e[0] for e in EDITS}:
        if not path.exists():
            print("\u274c ABORT (nothing written): missing %s" % path); sys.exit(1)
        new[path] = path.read_text()
    for (path, old, repl) in EDITS:
        c = new[path].count(old)
        print("  %-20s anchor=%d (want 1)" % (path.name, c))
        if c != 1:
            print("\u274c ABORT (nothing written): anchor x%d in %s" % (c, path.name)); sys.exit(1)
        if repl.split("\n")[0] in new[path]:
            print("\u274c ABORT (nothing written): %s already has the new block" % path.name); sys.exit(1)
        new[path] = new[path].replace(old, repl, 1)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK"); return
    for path, text in new.items():
        shutil.copy2(path, BAKDIR / (path.name + ".pre058.bak"))
        path.write_text(text); print("  patched %s (.bak saved)" % path.name)
    print("\u2705 APPLIED (ROADMAP_V2 s9 + READ_FIRST s14)")

if __name__ == "__main__":
    main()
