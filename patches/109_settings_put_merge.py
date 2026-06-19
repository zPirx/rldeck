#!/usr/bin/env python3
"""109: settings PUT deep-merges incoming over disk (was full overwrite) so concurrent whole-blob writers don't clobber."""
import sys, ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "apps" / "rldeck" / "api" / "routers" / "settings.py"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "settings.py.pre109.bak"

OLD = '''async def save_settings(request: Request):
    data = await request.json()
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(SETTINGS_FILE, "w") as f:
        json.dump(data, f, indent=2)
    return {"ok": True}'''

NEW = '''async def save_settings(request: Request):
    data = await request.json()
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    # Deep-merge incoming over what's on disk so independent whole-blob/delta
    # writers (SettingsTab + the usePersistentState hook) never clobber keys.
    current = {}
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r") as f:
                current = json.load(f)
        except Exception:
            current = {}
    for k, v in data.items():
        if isinstance(v, dict) and isinstance(current.get(k), dict):
            current[k] = {**current[k], **v}
        else:
            current[k] = v
    with open(SETTINGS_FILE, "w") as f:
        json.dump(current, f, indent=2)
    return {"ok": True}'''

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED settings.py from %s" % BAK.name); return
    src = TGT.read_text(encoding="utf-8")
    n = src.count(OLD)
    if n != 1:
        print("\u274c ABORT (nothing written): anchor count=%d (expected 1)" % n); return
    out = src.replace(OLD, NEW, 1)
    try:
        ast.parse(out)
    except SyntaxError as e:
        print("\u274c ABORT (nothing written): ast.parse failed: %s" % e); return
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 1 anchor x1; ast clean; PUT now deep-merges"); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED settings.py: PUT deep-merge | .bak docs/.bak/%s" % BAK.name)

if __name__ == "__main__":
    main()
