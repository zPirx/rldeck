#!/usr/bin/env python3
"""136: turn-end size cap - collapse oversized non-ephemeral tool results (0.7); pinned auto-excluded by live_tool_result_ids."""
import sys, ast, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "apps" / "rldeck" / "api" / "services" / "autopilot_manager.py"
BAK_DIR = ROOT / "docs" / ".bak"
BAK = BAK_DIR / "autopilot_manager.py.pre136.bak"

CHECK = "\u2705"
CROSS = "\u274c"
GLASS = "\U0001f50d"

DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(msg):
    print(f"{CROSS} ABORT (nothing written): {msg}")
    sys.exit(1)

if REV:
    if not BAK.exists():
        abort("no .bak to revert")
    shutil.copy2(BAK, TARGET)
    print(f"{CHECK} REVERTED {TARGET.name} from {BAK.name}")
    sys.exit(0)

src = TARGET.read_text(encoding="utf-8")

ANCHOR_METHOD = "    def append_message(self, message: Dict[str, Any]) -> None:"
ANCHOR_CALL = "                self._sweep_ephemeral_results(keep_latest=False)"

for name, anc in (("append_message", ANCHOR_METHOD), ("turn-end sweep", ANCHOR_CALL)):
    got = src.count(anc)
    if got != 1:
        abort(f"anchor '{name}' found {got}x (want 1)")

if "_sweep_oversized_results" in src:
    abort("already applied (_sweep_oversized_results present)")

NEW_METHOD = '''    RESULT_SIZE_CAP_TOKENS = 8000  # 136: a single non-ephemeral tool result over this
    # lingers across turns -> collapse at turn-end (0.7). ~1/3 of the 24000 soft threshold.

    def _sweep_oversized_results(self, cap_tokens: int) -> int:
        """Collapse non-ephemeral tool results larger than cap_tokens at turn-end (0.7).
        The agent already consumed the result on its own turn; this stops it LINGERING.
        Reversible (evict_turns -> in_context=2 + stub); pinned rows are excluded by
        live_tool_result_ids. Ephemeral tools are owned by _sweep_ephemeral_results."""
        from apps.rldeck.api.services.autopilot.context.tokenizer import get_counter
        counter = get_counter("qwen3")
        names: Dict[str, Any] = {}
        for m in self._session_history:
            if m.get("role") == "assistant":
                for tc in (m.get("tool_calls") or []):
                    names[tc.get("id")] = (tc.get("function") or {}).get("name")
        cids: List[str] = []
        for m in self._session_history:
            if m.get("role") != "tool":
                continue
            cid = m.get("tool_call_id")
            if names.get(cid) in self.EPHEMERAL_TOOLS:
                continue
            if counter.count_text(str(m.get("content", ""))) > cap_tokens:
                cids.append(cid)
        if not cids:
            return 0
        from apps.rldeck.api.services.autopilot.store.store_files import live_tool_result_ids, evict_turns
        eids = live_tool_result_ids(self._session_id, cids)
        if not eids:
            return 0
        n = evict_turns(eids, self._session_id,
                        stub="[auto-collapsed: oversized tool result - recall to view]")
        if n:
            self._refresh_active_context()
        return n

'''

NEW_CALL = (ANCHOR_CALL + "\n"
            "                self._sweep_oversized_results(self.RESULT_SIZE_CAP_TOKENS)")

patched = src.replace(ANCHOR_METHOD, NEW_METHOD + ANCHOR_METHOD, 1)
patched = patched.replace(ANCHOR_CALL, NEW_CALL, 1)

try:
    ast.parse(patched)
except SyntaxError as e:
    abort(f"ast.parse failed: {e}")

if patched.count("_sweep_oversized_results") != 2:
    abort(f"expected 2 refs (def+call), got {patched.count('_sweep_oversized_results')}")
if patched.count("RESULT_SIZE_CAP_TOKENS") != 2:
    abort(f"expected 2 const refs, got {patched.count('RESULT_SIZE_CAP_TOKENS')}")

if DRY:
    print(f"{GLASS} DRY RUN OK - 2 anchors matched 1x; ast.parse clean; "
          f"+method _sweep_oversized_results, +turn-end call, +const RESULT_SIZE_CAP_TOKENS=8000")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(TARGET, BAK)
TARGET.write_text(patched, encoding="utf-8")
print(f"{CHECK} APPLIED {TARGET.name}: +_sweep_oversized_results + turn-end call "
      f"+ RESULT_SIZE_CAP_TOKENS=8000 (.bak -> {BAK.name})")
