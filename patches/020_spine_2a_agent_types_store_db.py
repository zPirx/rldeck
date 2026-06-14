#!/usr/bin/env python3
"""Port 2a: land autopilot/agent_types.py (verbatim) + autopilot/store/store_db.py (reseated).
GOTCHA: db -> data/db/autopilot_store.db, repo-root autodetect (no DEV_CENTER env),
        agent_types import rehomed; fs_commits table kept inert per 0.2."""
import sys, ast
from pathlib import Path

ROOT  = Path(__file__).resolve().parent.parent
SRC   = ROOT / "docs" / "dev_center_ref" / "code"
PKG   = ROOT / "apps" / "rldeck" / "api" / "services" / "autopilot"
STORE = PKG / "store"
CHK   = "\u2713"
DRY   = "--dry-run" in sys.argv
REV   = "--revert" in sys.argv

def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)

if REV:
    removed = []
    for f in (PKG/"agent_types.py", STORE/"store_db.py", STORE/"__init__.py"):
        if f.exists(): f.unlink(); removed.append(str(f.relative_to(ROOT)))
    print("REVERTED - removed %d file(s): %s" % (len(removed), ", ".join(removed) or "none"))
    sys.exit(0)

ag_src, sd_src = SRC/"agent_types.py", SRC/"store_db.py"
for f in (ag_src, sd_src):
    if not f.exists(): abort("missing source: %s" % f)
agent_txt = ag_src.read_text(encoding="utf-8")
store_txt = sd_src.read_text(encoding="utf-8")

subs = [
    ('DB_FILENAME = "session_store.db"',
     'DB_FILENAME = "autopilot_store.db"'),
    ('return _project_root() / ".dev_center" / DB_FILENAME',
     'return _project_root() / "data" / "db" / DB_FILENAME'),
    ('    root = os.environ.get("DEV_CENTER_PROJECT_ROOT") or "."\n    return Path(root).resolve()',
     '    root = os.environ.get("RLDECK_PROJECT_ROOT")\n'
     '    if root:\n'
     '        return Path(root).resolve()\n'
     '    p = Path(__file__).resolve()\n'
     '    for parent in p.parents:\n'
     '        if (parent / "pyproject.toml").exists():\n'
     '            return parent\n'
     '    return Path.cwd().resolve()'),
    ('from dev_center.core.agent_types import (',
     'from apps.rldeck.api.services.autopilot.agent_types import ('),
]
for old, new in subs:
    n = store_txt.count(old)
    if n != 1: abort("store_db anchor x%d (want 1): %r" % (n, old[:48]))
    store_txt = store_txt.replace(old, new, 1)

store_txt = store_txt.replace(
    '    # Legacy RLDECK_PROJECT_ROOT fallback retained for old launchers; drop once\n'
    '    # all setters use DEV_CENTER_PROJECT_ROOT.\n', "", 1)

for name, txt in (("store_db", store_txt), ("agent_types", agent_txt)):
    if "dev_center" in txt: abort("%s still references dev_center after reseat" % name)
    try: ast.parse(txt)
    except SyntaxError as e: abort("ast.parse %s: %s" % (name, e))

if DRY:
    print("would write autopilot/agent_types.py (%d L) + autopilot/store/store_db.py (%d L) + 2 __init__.py"
          % (agent_txt.count(chr(10)), store_txt.count(chr(10))))
    print(CHK + " DRY RUN OK"); sys.exit(0)

STORE.mkdir(parents=True, exist_ok=True)
for d in (PKG, STORE):
    init = d / "__init__.py"
    if not init.exists(): init.write_text("", encoding="utf-8")
(PKG/"agent_types.py").write_text(agent_txt, encoding="utf-8")
(STORE/"store_db.py").write_text(store_txt, encoding="utf-8")
print("APPLIED - agent_types.py (%d L) + store/store_db.py (%d L); db -> data/db/autopilot_store.db"
      % (agent_txt.count(chr(10)), store_txt.count(chr(10))))
