#!/usr/bin/env python3
"""076: dev-center VISUAL-EXPAND backend - history_ui (tagged timeline) + load_folded_range (on-demand raw) + /history_ui + /folded_range. Pure reads."""
import sys, ast, shutil
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
BAK_DIR = ROOT / "docs/.bak"
CHECK, CROSS, GLASS = "\u2705", "\u274c", "\U0001f50d"

STORE   = ROOT / "apps/rldeck/api/services/autopilot/store/store_compaction.py"
MANAGER = ROOT / "apps/rldeck/api/services/autopilot_manager.py"
ROUTER  = ROOT / "apps/rldeck/api/routers/autopilot.py"

STORE_FUNCS = '''def history_ui(session_id):
    """UI projection of the active timeline: raw in-context turns + standing
    summaries (FULL body) tagged with kind + covered seq range, seq-ordered
    (summary at covers_from_seq-0.5, its real position). Folded raw (in_context=0)
    is omitted - it lives behind the container's 'show original'. Read-only;
    mirrors load_active_context's visibility rules but emits dicts with seq+kind
    for the chat render (the LLM path keeps using load_active_context)."""
    c = connect()
    try:
        rows = c.execute(
            "SELECT t.event_id, t.role, t.content, COALESCE(t.in_context,1), "
            "       COALESCE(t.pinned,0), e.seq, t.evict_stub "
            "FROM chat_turns t JOIN events e ON e.id = t.event_id "
            "WHERE e.session_id = ? AND t.status = 'active' "
            "ORDER BY e.seq ASC", (session_id,)).fetchall()
        out = []
        for (tid, role, content, in_ctx, pinned, seq, stub) in rows:
            if role == "compaction":
                continue
            if in_ctx == 0 and not pinned:
                continue
            if in_ctx == 2 and not pinned:
                content = stub or "[evicted from context]"
            out.append({"seq": float(seq), "kind": "turn",
                        "role": role, "content": content or ""})
        srows = c.execute(
            "SELECT s.event_id, s.body, s.level, s.covers_from_seq, "
            "       s.covers_to_seq, COALESCE(s.in_context,1), e.seq "
            "FROM summaries s JOIN events e ON e.id = s.event_id "
            "WHERE e.session_id = ? AND e.stream = 'chat' "
            "ORDER BY e.seq ASC", (session_id,)).fetchall()
        for (sid_, body, level, cf, ct, in_ctx, seq) in srows:
            if in_ctx == 0:
                continue
            sort_key = (cf - 0.5) if cf is not None else float(seq)
            out.append({"seq": sort_key, "kind": "compaction",
                        "role": "compaction", "content": body or "",
                        "covers_from_seq": cf, "covers_to_seq": ct,
                        "level": level})
        out.sort(key=lambda x: x["seq"])
        return out
    except Exception:
        return []
    finally:
        c.close()


def load_folded_range(session_id, from_seq, to_seq):
    """VISUAL-EXPAND read: the raw turns a compaction folded (in_context=0)
    within [from_seq, to_seq], as UI dicts (seq/role/content). Pure read, no
    context cost; never raises -> [] so the UI shows 'nothing to expand'."""
    if from_seq is None and to_seq is None:
        return []
    c = connect()
    try:
        lo = from_seq if from_seq is not None else -1
        hi = to_seq if to_seq is not None else (1 << 62)
        rows = c.execute(
            "SELECT t.role, t.content, e.seq "
            "FROM chat_turns t JOIN events e ON e.id = t.event_id "
            "WHERE e.session_id = ? AND e.seq BETWEEN ? AND ? "
            "AND COALESCE(t.in_context,1) = 0 "
            "ORDER BY e.seq ASC", (session_id, lo, hi)).fetchall()
        return [{"seq": r[2], "role": r[0], "content": r[1] or ""} for r in rows]
    except Exception:
        return []
    finally:
        c.close()


'''

MANAGER_METHODS = '''
    def get_history_ui(self) -> List[Dict[str, Any]]:
        """Tagged UI timeline (turns + compaction containers w/ seq ranges)."""
        from apps.rldeck.api.services.autopilot.store.store_compaction import history_ui
        return history_ui(self._session_id)

    def load_folded_range(self, from_seq, to_seq) -> List[Dict[str, Any]]:
        """Raw turns a compaction folded (on-demand 'show original')."""
        from apps.rldeck.api.services.autopilot.store.store_compaction import (
            load_folded_range as _lfr)
        return _lfr(self._session_id, from_seq, to_seq)
'''

ROUTER_ROUTES = '''@router.get("/history_ui")
async def get_history_ui():
    """Tagged UI timeline: turns + compaction containers (kind + seq range).
    The chat renders compaction items as collapsible summary containers."""
    return {"items": get_manager().get_history_ui()}


@router.get("/folded_range")
async def get_folded_range(from_seq: int | None = None, to_seq: int | None = None):
    """The raw turns a compaction folded - on-demand expand, costs no context."""
    return {"items": get_manager().load_folded_range(from_seq, to_seq)}


'''

FILES = [
    (STORE, BAK_DIR / "store_compaction.py.pre076.bak", True, [
        ("insert history_ui + load_folded_range",
         "def load_active_context(session_id, include_hidden=False, max_seq=None):",
         STORE_FUNCS + "def load_active_context(session_id, include_hidden=False, max_seq=None):", 1),
    ]),
    (MANAGER, BAK_DIR / "autopilot_manager.py.pre076.bak", True, [
        ("add get_history_ui + load_folded_range methods",
         "    def get_history(self) -> List[Dict[str, Any]]:\n        return list(self._session_history)",
         "    def get_history(self) -> List[Dict[str, Any]]:\n        return list(self._session_history)\n" + MANAGER_METHODS, 1),
    ]),
    (ROUTER, BAK_DIR / "autopilot.py.pre076.bak", True, [
        ("add /history_ui + /folded_range routes",
         '@router.get("/summaries")',
         ROUTER_ROUTES + '@router.get("/summaries")', 1),
    ]),
]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        for target, bak, _p, _e in FILES:
            if bak.exists():
                shutil.copy2(bak, target); print(f"{CHECK} REVERTED {target.name}")
            else:
                print(f"{CROSS} no .bak for {target.name}")
        return

    staged = []
    for target, bak, is_py, edits in FILES:
        src = target.read_text(); out = src
        for label, old, new, want in edits:
            got = out.count(old)
            if got != want:
                print(f"{CROSS} ABORT (nothing written): [{target.name}] '{label}' x{got}, expected x{want}"); return
            out = out.replace(old, new, 1)
        if is_py:
            try: ast.parse(out)
            except SyntaxError as e:
                print(f"{CROSS} ABORT (nothing written): [{target.name}] ast.parse: {e}"); return
        staged.append((target, bak, src, out, len(edits)))

    if mode == "--dry-run":
        for target, _bak, src, out, n in staged:
            print(f"{GLASS} [{target.name}] {n} anchors matched, +{out.count(chr(10)) - src.count(chr(10))} lines")
        print(f"{CHECK} DRY RUN OK"); return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    for target, bak, _src, out, n in staged:
        shutil.copy2(target, bak); target.write_text(out)
        print(f"{CHECK} APPLIED {target.name}: {n} edits (.bak -> {bak.name})")

if __name__ == "__main__":
    main()
