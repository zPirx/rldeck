#!/usr/bin/env python3
"""192: H4 step-1 purge - remove host originals of ephemeral-sweep/size-cap/keep-from/dup-cleanup (merged into agentkern; both firing = double eviction). Gotcha: exact-text block deletion; kwarg line must collapse to ')'."""
import sys, shutil, ast
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
MGR = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
BAK = ROOT / "docs/.bak" / (MGR.name + ".pre192.bak")

if REV:
    shutil.copy(BAK, MGR); print("REVERTED"); sys.exit(0)

src = MGR.read_text()

SCHEMA_BLOCK = '''    {
        "type": "function",
        "function": {
            "name": "cleanup_duplicates",
            "description": "Evict every turn flagged as an exact duplicate of an earlier turn (is_duplicate_of in the context manifest). Reversible, never touches pinned or already-evicted turns; the earlier canonical copy of each duplicate stays in context. Reclaims tokens lost to repeated reads or tool results.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
'''
HOOK_BLOCK = '''        try:  # 126: ephemeral context hygiene (0.7)
            _role = message.get("role")
            if _role == "assistant" and not message.get("tool_calls"):
                self._sweep_ephemeral_results(keep_latest=False)
                self._sweep_oversized_results(self.RESULT_SIZE_CAP_TOKENS)
            elif _role == "tool":
                self._sweep_ephemeral_results(keep_latest=True)
        except Exception as _e:
            logger.warning("[ephemeral] sweep failed: %s", _e)
'''
KW_OLD = '''keep_recent_tokens=keep_recent, keep_head_turns=keep_head,
            choose_keep_from=(_choose_keep_from if (opts.get("agent_keep_from", True) and not force) else None))'''
KW_NEW = 'keep_recent_tokens=keep_recent, keep_head_turns=keep_head)'
DISPATCH_LINE = '            "cleanup_duplicates":          self._tool_cleanup_duplicates,\n'

def span(text, start_anchor, end_anchor, include_end):
    """Return (i, j) of block from start_anchor to end_anchor (exclusive unless include_end)."""
    i = text.find(start_anchor)
    if i < 0: return None
    j = text.find(end_anchor, i)
    if j < 0: return None
    return (i, j + (len(end_anchor) if include_end else 0))

checks = []
def must(name, cond): checks.append((name, cond)); return cond

must("schema block x1", src.count(SCHEMA_BLOCK) == 1)
must("hook block x1", src.count(HOOK_BLOCK) == 1)
must("kwarg x1", src.count(KW_OLD) == 1)
must("dispatch line x1", src.count(DISPATCH_LINE) == 1)
eph = span(src, '    EPHEMERAL_TOOLS = {"context_manifest"', '    def append_message', False)
must("EPHEMERAL..sweeps span found", eph is not None)
kf  = span(src, '        async def _choose_keep_from(messages, candidate_cut):', '            return _val\n', True)
must("keep-from closure span found", kf is not None)
tcd = span(src, '    async def _tool_cleanup_duplicates', '"stub": "[duplicate of an earlier turn]"})\n', True)
must("_tool_cleanup_duplicates span found", tcd is not None)

for name, ok in checks:
    print(("  OK  " if ok else "  X   ") + name)
if not all(c for _, c in checks):
    print("ABORT (nothing written): anchor mismatch"); sys.exit(1)

# apply deletions back-to-front (offsets stay valid)
spans = sorted([eph, kf, tcd], reverse=True)
out = src
for i, j in spans:
    out = out[:i] + out[j:]
out = out.replace(SCHEMA_BLOCK, "").replace(HOOK_BLOCK, "").replace(KW_OLD, KW_NEW).replace(DISPATCH_LINE, "")

ast.parse(out)  # syntax gate
removed = len(src.splitlines()) - len(out.splitlines())
print(f"  OK  ast.parse; removing {removed} lines from {MGR.name}")

if DRY:
    print("DRY RUN OK  \u2705"); sys.exit(0)
BAK.parent.mkdir(exist_ok=True)
shutil.copy(MGR, BAK)
MGR.write_text(out)
print(f"WROTE {MGR} (-{removed} lines, bak -> docs/.bak/)")
print("APPLIED  \u2705")
