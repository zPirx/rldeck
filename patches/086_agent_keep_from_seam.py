#!/usr/bin/env python3
"""086: agent keep-from seam - pure resolve_effective_cut + injected choose_keep_from hook (default None = no-op)."""
import sys, ast, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"

F1 = ROOT / "apps/rldeck/api/services/autopilot/context/compaction.py"
RESOLVE = "\n".join([
    "def resolve_effective_cut(messages, candidate_cut, proposed):",
    '    """Agent keep-from layer: the agent may only PROTECT more recent turns -',
    "    pull the cut EARLIER than the deterministic candidate, never fold closer.",
    '    Snap the proposed index back to a turn start; ignore out-of-range."""',
    "    if not isinstance(proposed, int):",
    "        return candidate_cut",
    "    if not (0 < proposed < candidate_cut):",
    "        return candidate_cut",
    "    snapped = proposed",
    "    for k in range(proposed, 0, -1):",
    "        if isinstance(messages[k], UserMessage):",
    "            snapped = k",
    "            break",
    "    return max(1, snapped)",
])
OLD1 = "def find_cut_point(messages, keep_recent_tokens, keep_head_turns=0):"
NEW1 = RESOLVE + "\n\n\n" + OLD1

F2 = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"
OLD2 = "        find_cut_point, serialize_conversation, extract_file_ops,"
NEW2 = "        find_cut_point, resolve_effective_cut, serialize_conversation, extract_file_ops,"

OLD3 = "                           keep_recent_tokens=20000, keep_head_turns=2):"
NEW3 = "                           keep_recent_tokens=20000, keep_head_turns=2, choose_keep_from=None):"

OLD4 = "\n".join([
    "    cut_idx = find_cut_point(messages, keep_recent_tokens, keep_head_turns)",
    "    if cut_idx <= 0:",
    "        return messages",
])
NEW4 = OLD4 + "\n" + "\n".join([
    "    if choose_keep_from is not None:",
    "        try:",
    "            _proposed = await choose_keep_from(messages, cut_idx)",
    "        except Exception:",
    "            _proposed = None",
    "        cut_idx = resolve_effective_cut(messages, cut_idx, _proposed)",
])

EDITS = [(F1, OLD1, NEW1), (F2, OLD2, NEW2), (F2, OLD3, NEW3), (F2, OLD4, NEW4)]

def validate():
    by_file = {}
    for f, old, _ in EDITS:
        by_file.setdefault(f, f.read_text())
    for f, old, new in EDITS:
        if by_file[f].count(old) != 1:
            print(f"\u274c ABORT (nothing written): {f.name} anchor matched {by_file[f].count(old)}x (expected 1)")
            sys.exit(1)
        by_file[f] = by_file[f].replace(old, new, 1)
    for f, src in by_file.items():
        ast.parse(src)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        n = 0
        for f in {e[0] for e in EDITS}:
            b = BAK / (f.name + ".pre086.bak")
            if b.exists():
                shutil.copy2(b, f); n += 1
        print(f"\u2705 REVERTED: restored {n} file(s) from docs/.bak/")
        return
    validate()
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 2 files, 4 anchors matched (1 each), ast.parse clean")
        return
    BAK.mkdir(parents=True, exist_ok=True)
    for f in {e[0] for e in EDITS}:
        shutil.copy2(f, BAK / (f.name + ".pre086.bak"))
    counts = {}
    for f, old, new in EDITS:
        f.write_text(f.read_text().replace(old, new, 1))
        counts[f.name] = counts.get(f.name, 0) + 1
    for name, c in counts.items():
        print(f"\u2705 APPLIED: {name} <- {c} anchor(s) replaced (.bak saved)")

main()
