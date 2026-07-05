#!/usr/bin/env python3
"""193: H4 step-3 swap - fork core -> agentkern package. Rewrites imports in host
files, rewrites maybe_compact_history onto agentkern's sync compact_messages
(asyncio.to_thread; model_config from connector.adapter.server_url), relocates
codec.py to host level, deletes the fork package. Gotcha: history->session_store."""
import sys, shutil, ast, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv
BAKDIR = ROOT / "docs/.bak"
FORK = ROOT / "apps/rldeck/api/services/autopilot"

HOSTS = [ROOT / p for p in (
    "apps/rldeck/api/services/autopilot_manager.py",
    "apps/rldeck/api/routers/autopilot.py",
    "apps/rldeck/api/websockets/metrics_ws.py",
    "apps/rldeck/api/main.py",
)]

if REV:
    for f in HOSTS:
        b = BAKDIR / (f.name + ".pre193.bak")
        if b.exists(): shutil.copy(b, f)
    print("REVERTED (host files only; fork delete NOT undone - use git)"); sys.exit(0)

MAP = [  # order matters: longest prefixes first
    ("apps.rldeck.api.services.autopilot.store.store_compaction", "agentkern.store_compaction"),
    ("apps.rldeck.api.services.autopilot.store.store_cleanup",    "agentkern.store_cleanup"),
    ("apps.rldeck.api.services.autopilot.store.store_files",      "agentkern.store_files"),
    ("apps.rldeck.api.services.autopilot.store.store_db",         "agentkern.store_db"),
    ("apps.rldeck.api.services.autopilot.store.history",          "agentkern.session_store"),
    ("apps.rldeck.api.services.autopilot.context.tokenizer",      "agentkern.tokenizer"),
    ("apps.rldeck.api.services.autopilot.context.compaction",     "agentkern.compaction"),
    ("apps.rldeck.api.services.autopilot.agent_types",            "agentkern.agent_types"),
    ("apps.rldeck.api.services.autopilot.codec",                  "apps.rldeck.api.services.autopilot_codec"),
]

COMPACT_OLD_START = "        async def _summarize(text):"
COMPACT_OLD_END = "            keep_recent_tokens=keep_recent, keep_head_turns=keep_head)"
COMPACT_NEW = '''        # 193: agentkern sync compact (asyncio.to_thread); summarizer + keep-from
        # live inside the package. TITLE prompt (081) lost - s9 upstream item.
        import asyncio as _aio
        from urllib.parse import urlparse as _up
        _u = _up(getattr(getattr(connector, "adapter", None), "server_url", "http://127.0.0.1:8080"))
        model_config = {"host": _u.hostname or "127.0.0.1", "port": _u.port or 8080}
        _copts = dict(opts)
        _copts["keep_head_turns"] = keep_head
        if force:
            _copts["force_compact_now"] = True
        new_msgs = await _aio.to_thread(
            compact_messages, msgs, model_config, _copts, self._session_id,
            keep_recent_tokens=keep_recent)'''

edits, checks = {}, []
def must(name, ok): checks.append((name, ok)); return ok

for f in HOSTS:
    src = f.read_text()
    out = src
    for old, new in MAP:
        out = out.replace(old, new)
    edits[f] = (src, out)

msrc, mout = edits[HOSTS[0]]
must("compact block start x1", mout.count(COMPACT_OLD_START) == 1)
i = mout.find(COMPACT_OLD_START)
j = mout.find(COMPACT_OLD_END, i)
must("compact block end found", j > i)
if j > i:
    mout = mout[:i] + COMPACT_NEW + mout[j + len(COMPACT_OLD_END):]
edits[HOSTS[0]] = (msrc, mout)

must("no fork refs left in hosts", all(
    "services.autopilot." not in o.replace("services.autopilot_codec", "") .replace("services.autopilot_manager", "")
    for _, o in edits.values()))
must("codec.py exists in fork", (FORK / "codec.py").exists())
for f, (_, o) in edits.items():
    try:
        ast.parse(o); must(f"ast {f.name}", True)
    except SyntaxError as e:
        must(f"ast {f.name}: {e}", False)

for name, ok in checks:
    print(("  OK  " if ok else "  X   ") + str(name))
if not all(ok for _, ok in checks):
    print("ABORT (nothing written): check failed"); sys.exit(1)

if DRY:
    print("would rewrite: " + ", ".join(f.name for f in edits))
    print("would move: fork codec.py -> services/autopilot_codec.py; rm -rf fork pkg")
    print("DRY RUN OK  \u2705"); sys.exit(0)

BAKDIR.mkdir(exist_ok=True)
for f, (_, o) in edits.items():
    shutil.copy(f, BAKDIR / (f.name + ".pre193.bak"))
    f.write_text(o)
    print(f"WROTE {f.relative_to(ROOT)}")
codec = (FORK / "codec.py").read_text().replace(
    "from apps.rldeck.api.services.autopilot.agent_types", "from agentkern.agent_types")
(ROOT / "apps/rldeck/api/services/autopilot_codec.py").write_text(codec)
shutil.rmtree(FORK)
print("MOVED codec.py -> apps/rldeck/api/services/autopilot_codec.py")
print(f"DELETED fork package ({FORK.relative_to(ROOT)})")
print("APPLIED  \u2705")
