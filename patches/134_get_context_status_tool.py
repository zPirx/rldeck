#!/usr/bin/env python3
"""134: add a cheap bounded get_context_status agent tool (used/breakdown/source/n_ctx/
headroom/threshold) so the agent can see its own budget + propose compaction. One gate."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MGR  = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
BAK  = ROOT / "docs/.bak" / "autopilot_manager.py.pre134.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

DISP_OLD = '            "get_status":                  self._tool_get_status,'
DISP_NEW = ('            "get_status":                  self._tool_get_status,\n'
            '            "get_context_status":          self._tool_get_context_status,')

SCHEMA_OLD = '''    {
        "type": "function",
        "function": {
            "name": "get_status",
            "description": "Returns the current training status: whether a run is active, current episode, preset name, and PID.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },'''
SCHEMA_NEW = SCHEMA_OLD + '''
    {
        "type": "function",
        "function": {
            "name": "get_context_status",
            "description": "Returns YOUR OWN context budget: used_tokens, breakdown (instructions/conversation/tool_schemas), source (server_exact|estimate), compact_threshold, headroom_to_threshold, over_soft_threshold, n_ctx and pct_of_max/near_hard_limit when the LLM server is up. Cheap and bounded - call it to check budget before/after heavy tools and to decide whether to evict or PROPOSE a compaction to the user.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },'''

METHOD = '''    async def _tool_get_context_status(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Cheap, bounded read of the agent's own context budget (0.7): used vs n_ctx vs
        the soft compaction threshold, so the agent can evict/compact or propose it."""
        est = self.estimate_tokens()
        used = int(est.get("total", 0))
        threshold = 24000
        try:
            import json as _json
            from pathlib import Path as _P
            root = _P(__file__).resolve()
            sp = None
            for _ in range(8):
                cand = root / "data" / "user_config" / "settings.json"
                if cand.exists():
                    sp = cand
                    break
                root = root.parent
            if sp:
                cfg = _json.loads(sp.read_text(encoding="utf-8"))
                threshold = int((cfg.get("rldeck_ap_inference") or {}).get("compact_threshold", 24000))
        except Exception:
            threshold = 24000
        n_ctx = None
        try:
            from apps.rldeck.api.routers.llm import get_server_props
            props = await get_server_props()
            n_ctx = props.get("n_ctx")
        except Exception:
            n_ctx = None
        out: Dict[str, Any] = {
            "used_tokens": used,
            "source": est.get("source", "estimate"),
            "breakdown": {
                "instructions": int(est.get("system_prompt", 0)),
                "conversation": int(est.get("conversation", 0)),
                "tool_schemas": int(est.get("tools", 0)),
            },
            "compact_threshold": threshold,
            "over_soft_threshold": used >= threshold,
            "headroom_to_threshold": threshold - used,
            "n_ctx": n_ctx,
        }
        if n_ctx:
            out["pct_of_max"] = round(100 * used / int(n_ctx))
            out["headroom_to_max"] = int(n_ctx) - used
            out["near_hard_limit"] = used > 0.9 * float(n_ctx)
        return out

'''
METHOD_ANCHOR = '    async def _tool_context_manifest(self, args: Dict[str, Any]) -> Dict[str, Any]:'

EDITS = [
    (DISP_OLD, DISP_NEW),
    (SCHEMA_OLD, SCHEMA_NEW),
    (METHOD_ANCHOR, METHOD + METHOD_ANCHOR),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if BAK.exists():
            MGR.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"{CHECK} REVERTED {MGR.name}")
        else:
            print(f"{CROSS} ABORT (nothing written): no .pre134 .bak")
        return
    src = MGR.read_text(encoding="utf-8")
    if "_tool_get_context_status" in src:
        print(f"{CROSS} ABORT (nothing written): already patched"); return
    for old, _ in EDITS:
        c = src.count(old)
        if c != 1:
            print(f"{CROSS} ABORT (nothing written): anchor count {c} != 1 for: {old.splitlines()[0][:46]}...")
            return
    new = src
    for old, rep in EDITS:
        new = new.replace(old, rep, 1)
    try:
        ast.parse(new)
    except SyntaxError as e:
        print(f"{CROSS} ABORT (nothing written): ast.parse {e}"); return
    if mode == "--dry-run":
        print(f"{GLASS} DRY RUN OK - dispatch + schema + method; ast-parse clean"); return
    BAK.parent.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    MGR.write_text(new, encoding="utf-8")
    print(f"{CHECK} APPLIED 134 - get_context_status tool (dispatch + schema + method); .bak -> {BAK.name}")

main()
