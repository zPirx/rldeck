#!/usr/bin/env python3
"""patch 099: WorkshopTab handleStop reads delete_on_interrupt from /api/settings, not the rldeck_settings_v1 localStorage shadow - retires the shadow key entirely."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK_DIR = ROOT / "docs/.bak"
REL = "frontend/src/components/workshop/WorkshopTab.tsx"
OLD = '''    const settings = JSON.parse(localStorage.getItem("rldeck_settings_v1") || "{}");'''
NEW = '''    const settings = await fetch("/api/settings").then(r => r.json()).catch(() => ({}));'''

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    bak = BAK_DIR / (Path(REL).name + ".pre099.bak")
    p = ROOT / REL

    if mode == "--revert":
        if bak.exists():
            shutil.copy2(bak, p); print("✅ REVERTED %s" % Path(REL).name)
        else:
            print("❌ ABORT (nothing written): no .bak at %s" % bak)
        return

    src = p.read_text(encoding="utf-8")
    if NEW in src and OLD not in src:
        print("❌ ABORT (nothing written): already patched")
        return
    c = src.count(OLD)
    if c != 1:
        print("❌ ABORT (nothing written): anchor matched %d times (expected 1)" % c)
        return

    new_src = src.replace(OLD, NEW, 1)

    if mode == "--dry-run":
        print("🔍 1 anchor matched 1x in WorkshopTab.tsx (delete_on_interrupt -> /api/settings)")
        print("🔍 ✅ DRY RUN OK")
        return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p, bak)
    p.write_text(new_src, encoding="utf-8")
    print("✅ APPLIED %s: delete_on_interrupt read from server; rldeck_settings_v1 retired; .bak -> %s" % (Path(REL).name, bak.name))

if __name__ == "__main__":
    main()
