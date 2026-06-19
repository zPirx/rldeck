#!/usr/bin/env python3
"""126: auto-collapse transient introspection results (ephemeral context, 0.7).
keep-latest mid-turn + full sweep at turn-end, via an append_message hook + a store lookup.
Edits: autopilot_manager.py (EPHEMERAL_TOOLS + 2 methods + hook), store_files.py (lookup)."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MGR  = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
SF   = ROOT / "apps/rldeck/api/services/autopilot/store/store_files.py"
BAKD = ROOT / "docs/.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

MGR_METHODS = '''    EPHEMERAL_TOOLS = {"context_manifest", "get_run_summary", "get_run_details", "compare_training_runs"}

    def _ephemeral_call_ids(self) -> List[str]:
        """tool_call_ids (in order) whose source tool is an EPHEMERAL_TOOL - resolved from
        in-memory history (the name lives on the assistant tool_call, not the result)."""
        names: Dict[str, Any] = {}
        for m in self._session_history:
            if m.get("role") == "assistant":
                for tc in (m.get("tool_calls") or []):
                    names[tc.get("id")] = (tc.get("function") or {}).get("name")
        out: List[str] = []
        for m in self._session_history:
            if m.get("role") == "tool" and names.get(m.get("tool_call_id")) in self.EPHEMERAL_TOOLS:
                out.append(m.get("tool_call_id"))
        return out

    def _sweep_ephemeral_results(self, keep_latest: bool = False) -> int:
        """Evict transient introspection results (0.7). keep_latest leaves the newest live
        (mid-turn); False collapses all (turn-end). Reversible (in_context=2)."""
        cids = self._ephemeral_call_ids()
        if keep_latest and cids:
            cids = cids[:-1]
        if not cids:
            return 0
        from apps.rldeck.api.services.autopilot.store.store_files import live_tool_result_ids, evict_turns
        eids = live_tool_result_ids(self._session_id, cids)
        if not eids:
            return 0
        n = evict_turns(eids, self._session_id, stub="[auto-collapsed: transient introspection result]")
        if n:
            self._refresh_active_context()
        return n

'''
MGR_ANCHOR = "    def append_message(self, message: Dict[str, Any]) -> None:\n"
HOOK_ANCHOR = '            logger.warning("[spine] save_turns failed (session=%s): %s", self._session_id, e)\n'
HOOK_ADD = '''        try:  # 126: ephemeral context hygiene (0.7)
            _role = message.get("role")
            if _role == "assistant" and not message.get("tool_calls"):
                self._sweep_ephemeral_results(keep_latest=False)
            elif _role == "tool":
                self._sweep_ephemeral_results(keep_latest=True)
        except Exception as _e:
            logger.warning("[ephemeral] sweep failed: %s", _e)
'''
SF_FUNC = '''

def live_tool_result_ids(session_id, tool_call_ids):
    """event_ids of in-context (in_context=1), non-pinned tool_result rows whose stored
    tool_call_id is in `tool_call_ids`. Feeds the ephemeral sweep (0.7). Pure read."""
    if not tool_call_ids:
        return []
    import json as _json
    want = set(tool_call_ids)
    c = connect()
    try:
        rows = c.execute(
            "SELECT t.event_id, t.tool_calls_json FROM chat_turns t "
            "JOIN events e ON e.id=t.event_id "
            "WHERE e.session_id=? AND t.role='tool_result' "
            "AND COALESCE(t.in_context,1)=1 AND COALESCE(t.pinned,0)=0",
            (session_id,)).fetchall()
    except Exception:
        return []
    finally:
        c.close()
    out = []
    for eid, tcj in rows:
        try:
            cid = (_json.loads(tcj or "{}") or {}).get("tool_call_id")
        except Exception:
            cid = None
        if cid in want:
            out.append(eid)
    return out
'''

def revert():
    ok = []
    for p in (MGR, SF):
        b = BAKD / (p.name + ".pre126.bak")
        if b.exists():
            p.write_text(b.read_text(encoding="utf-8"), encoding="utf-8"); ok.append(p.name)
    print(f"{CHECK} REVERTED {', '.join(ok)}" if ok else f"{CROSS} ABORT (nothing written): no .pre126 .bak")

def build():
    mgr = MGR.read_text(encoding="utf-8"); sf = SF.read_text(encoding="utf-8"); notes = []
    if "_sweep_ephemeral_results" in mgr:
        notes.append("manager already patched (skip)")
    else:
        if mgr.count(MGR_ANCHOR) != 1:  return None, None, f"manager methods anchor {mgr.count(MGR_ANCHOR)} != 1"
        if mgr.count(HOOK_ANCHOR) != 1: return None, None, f"manager hook anchor {mgr.count(HOOK_ANCHOR)} != 1"
        mgr = mgr.replace(MGR_ANCHOR, MGR_METHODS + MGR_ANCHOR, 1).replace(HOOK_ANCHOR, HOOK_ANCHOR + HOOK_ADD, 1)
        notes.append("manager: +EPHEMERAL_TOOLS +2 methods +1 hook")
    if "live_tool_result_ids" in sf:
        notes.append("store_files already patched (skip)")
    else:
        sf = sf.rstrip("\n") + "\n" + SF_FUNC
        notes.append("store_files: +live_tool_result_ids")
    for label, txt in (("manager", mgr), ("store_files", sf)):
        try: ast.parse(txt)
        except SyntaxError as e: return None, None, f"{label} ast.parse: {e}"
    return mgr, sf, "; ".join(notes)

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert": return revert()
    mgr, sf, note = build()
    if mgr is None:
        print(f"{CROSS} ABORT (nothing written): {note}"); return
    if mode == "--dry-run":
        print(f"{GLASS} DRY RUN OK - {note}; both files ast-parse clean"); return
    BAKD.mkdir(parents=True, exist_ok=True)
    (BAKD / (MGR.name + ".pre126.bak")).write_text(MGR.read_text(encoding="utf-8"), encoding="utf-8")
    (BAKD / (SF.name + ".pre126.bak")).write_text(SF.read_text(encoding="utf-8"), encoding="utf-8")
    MGR.write_text(mgr, encoding="utf-8"); SF.write_text(sf, encoding="utf-8")
    print(f"{CHECK} APPLIED 126 - {note}; .bak -> docs/.bak/*.pre126.bak")

main()
