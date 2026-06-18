#!/usr/bin/env python3
"""087: wire the real LLM-backed keep-from resolver into maybe_compact_history (feeds 086 seam)."""
import sys, ast, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK = ROOT / "docs" / ".bak"
F = ROOT / "apps/rldeck/api/services/autopilot_manager.py"

OLD = "\n".join([
    "        new_msgs = await compact_messages(",
    "            msgs, _summarize, self._session_id,",
    "            keep_recent_tokens=keep_recent, keep_head_turns=keep_head)",
])
NEW = "\n".join([
    "        async def _choose_keep_from(messages, candidate_cut):",
    "            # 087: list the about-to-be-folded turns near the cut; the agent",
    "            # returns the EARLIEST index that must stay live (or NONE).",
    "            # resolve_effective_cut clamps/snaps - the agent can only PROTECT.",
    "            import re as _re",
    "            from apps.rldeck.api.services.autopilot.agent_types import CompactionMessage as _CM",
    "            lo = max(0, candidate_cut - 20)",
    "            lines = []",
    "            for _idx in range(lo, candidate_cut):",
    "                _m = messages[_idx]",
    "                if isinstance(_m, _CM):",
    "                    continue",
    "                _role = getattr(_m, \"role\", type(_m).__name__)",
    "                _body = (getattr(_m, \"content\", \"\") or \"\")[:300].replace(\"\\n\", \" \")",
    "                lines.append(f\"[{_idx}] {_role}: {_body}\")",
    "            kf_prompt = (",
    "                \"These conversation turns are about to be folded into a summary \"",
    "                \"to reclaim context. If any is still load-bearing for the current \"",
    "                \"task and must stay verbatim, reply with one line 'KEEP-FROM: \"",
    "                \"<index>' giving the EARLIEST such turn's [index] - everything from \"",
    "                \"there on stays live. If nothing must be kept, reply 'KEEP-FROM: \"",
    "                \"NONE'. Reply with ONLY that one line.\\n\\n\" + \"\\n\".join(lines))",
    "            kfopts = {\"temperature\": 0.0, \"enable_thinking\": False, \"max_tokens\": 32}",
    "            _acc = []",
    "            async for _delta in connector.stream_completion_async(",
    "                    messages=[{\"role\": \"user\", \"content\": kf_prompt}],",
    "                    tools=None, options=kfopts):",
    "                _p = _delta.get(\"content\")",
    "                if _p:",
    "                    _acc.append(_p)",
    "            _mt = _re.search(r\"KEEP-FROM:\\s*(\\d+)\", \"\".join(_acc))",
    "            _val = int(_mt.group(1)) if _mt else None",
    "            if _val is not None:",
    "                logger.info(\"[autopilot] keep-from: agent protects from index %d\", _val)",
    "            return _val",
    "        new_msgs = await compact_messages(",
    "            msgs, _summarize, self._session_id,",
    "            keep_recent_tokens=keep_recent, keep_head_turns=keep_head,",
    "            choose_keep_from=(_choose_keep_from if opts.get(\"agent_keep_from\", True) else None))",
])

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    b = BAK / (F.name + ".pre087.bak")
    if mode == "--revert":
        if b.exists():
            shutil.copy2(b, F); print("\u2705 REVERTED: autopilot_manager.py from docs/.bak/")
        return
    src = F.read_text()
    n = src.count(OLD)
    if n != 1:
        print(f"\u274c ABORT (nothing written): compact_messages call matched {n}x (expected 1)")
        sys.exit(1)
    out = src.replace(OLD, NEW, 1)
    ast.parse(out)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 1 anchor matched, ast.parse clean, +1 nested resolver")
        return
    BAK.mkdir(parents=True, exist_ok=True)
    shutil.copy2(F, b)
    F.write_text(out)
    print("\u2705 APPLIED: autopilot_manager.py <- _choose_keep_from wired (1 anchor, .bak saved)")

main()
