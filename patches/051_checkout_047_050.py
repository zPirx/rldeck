#!/usr/bin/env python3
"""patch 051: checkout 047-050 - ROADMAP s4/s8/s9 baseline+done+debt + READ_FIRST scar."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
CHK, CRS, MAG = "\u2705", "\u274c", "\U0001f50d"
RM = ROOT / "docs" / "ROADMAP_V2.md"
RF = ROOT / "docs" / "READ_FIRST_CLAUDE.md"

EDITS = [
    (RM, "- SSE tool-calling loop (`_run_agent_loop`, max 10 rounds),",
     "- **Context manifest endpoint + test lane (047-050):** GET /api/autopilot/manifest\n"
     "  over store_cleanup.context_manifest (panel data path, one backend); isolated-store\n"
     "  pytest fixture (RLDECK_PROJECT_ROOT) + persistence/eviction/manifest + one-gate\n"
     "  dispatch/guardrail/confirmed-delete tests (11 green, TF-free); delete-run confirmed\n"
     "  path fixed (delete_training_run); frozen-TUI tests quarantined.\n"
     "- SSE tool-calling loop (`_run_agent_loop`, max 10 rounds),"),
    (RM, "add autopilot tests (dispatch, guardrails, confirmation, persistence).",
     "add autopilot tests (dispatch, guardrails, confirmation, persistence). [DONE 048-050:"
     " persistence/eviction/manifest + dispatch/guardrail/confirmed-delete, 11 green; TUI quarantined]"),
    (RM, "calls `mm.delete_run`",
     "calls `mm.delete_run` [RESOLVED 050 -> delete_training_run, regression-guarded]"),
    (RM, "**New debt (checkout 037-043):**",
     "**New debt (checkout 047-050):**\n"
     "- pytest-asyncio installed in `rldeck_gpu` (DEV only, NOT in requirements); the cheap\n"
     "  autopilot test lane wraps async calls in `asyncio.run` so it stays plugin-independent.\n"
     "  6 core-test modules (agents/core/features/training) still fail COLLECTION on TF/torch +\n"
     "  the PyO3 0.21 vs py3.14 mismatch - run the autopilot lane by path until the env debt clears.\n"
     "\n**New debt (checkout 037-043):**"),
    (RF, "feed recon to `bash` over stdin as ONE heredoc; never a `/tmp/*.sh` scratch file.",
     "feed recon to `bash` over stdin as ONE heredoc; never a `/tmp/*.sh` scratch file.\n"
     "- A plugin-gated async test lane goes RED if the plugin is absent (pytest-asyncio;\n"
     "  asyncio_mode=auto is dead config without it) - wrap cheap async tests in `asyncio.run`\n"
     "  so the lane is self-contained, and ALWAYS set RLDECK_PROJECT_ROOT in state-mutating\n"
     "  tests (isolated store, the s14 ghost)."),
]


def main(mode):
    files = {e[0] for e in EDITS}
    if mode == "--revert":
        ok = True
        for f in files:
            b = BAK / f"{f.name}.pre051.bak"
            if b.exists():
                shutil.copy2(b, f); print(f"{CHK} reverted {f.name}")
            else:
                print(f"{CRS} no backup {b.name}"); ok = False
        print(f"{CHK} REVERTED" if ok else f"{CRS} ABORT: missing backups")
        return 0 if ok else 1

    texts = {}
    for f in files:
        if not f.exists():
            print(f"{CRS} ABORT (nothing written): missing {f}"); return 1
        texts[f] = f.read_text()
    seen = []
    for f, find, repl in EDITS:
        n = texts[f].count(find)
        if n != 1:
            print(f"{CRS} ABORT (nothing written): anchor x{n} != 1 in {f.name}: {find[:46]}"); return 1
        texts[f] = texts[f].replace(find, repl, 1)
        seen.append((f.name, find[:46]))

    if mode == "--dry-run":
        for name, a in seen:
            print(f"{MAG} {name}: anchor x1 OK <- {a}")
        print(f"{CHK} DRY RUN OK"); return 0

    BAK.mkdir(parents=True, exist_ok=True)
    for f in files:
        shutil.copy2(f, BAK / f"{f.name}.pre051.bak")
        f.write_text(texts[f])
        print(f"{CHK} {f.name}: merge-patched (backup {f.name}.pre051.bak)")
    print(f"{CHK} APPLIED"); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "--apply"))
