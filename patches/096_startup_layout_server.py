#!/usr/bin/env python3
"""patch 096: migrate startup_layout (fav) off the rldeck_settings_v1 localStorage shadow onto /api/settings (App.tsx + LoadLayoutDialog)."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BAK_DIR = ROOT / "docs/.bak"

EDITS = [
  ("frontend/src/components/LoadLayoutDialog.tsx",
'''    const s = localStorage.getItem("rldeck_settings_v1");
    if (s) {
      try { setDefaultLayout(JSON.parse(s).startup_layout || ""); } catch {}
    }''',
'''    fetch("/api/settings").then(r => r.json()).then(d => setDefaultLayout(d.startup_layout || "")).catch(() => {});'''),

  ("frontend/src/components/LoadLayoutDialog.tsx",
'''    const s = localStorage.getItem("rldeck_settings_v1");
    const settings = s ? JSON.parse(s) : {};
    settings.startup_layout = newDef;
    localStorage.setItem("rldeck_settings_v1", JSON.stringify(settings));''',
'''    fetch("/api/settings").then(r => r.json()).then(settings => {
      settings.startup_layout = newDef;
      return fetch("/api/settings", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(settings) });
    }).catch(() => {});'''),

  ("frontend/src/App.tsx",
'''          const s = localStorage.getItem("rldeck_settings_v1");
          const defLayout = s ? JSON.parse(s).startup_layout : "";
          if (defLayout && data[defLayout]) {
            updateLayout(data[defLayout]);
          }''',
'''          fetch("/api/settings").then(sr => sr.json()).then(sd => {
            const defLayout = sd.startup_layout || "";
            if (defLayout && data[defLayout]) {
              updateLayout(data[defLayout]);
            }
          }).catch(() => {});'''),
]

def build():
    file_src = {}
    for rel, old, new in EDITS:
        cur = file_src.get(rel)
        if cur is None:
            cur = (ROOT / rel).read_text(encoding="utf-8")
        if old not in cur:
            return None, "%s: anchor not found (already patched or drift)" % rel
        if cur.count(old) != 1:
            return None, "%s: anchor matched %d times (expected 1)" % (rel, cur.count(old))
        file_src[rel] = cur.replace(old, new, 1)
    return file_src, None

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"

    if mode == "--revert":
        done = []
        for rel in {e[0] for e in EDITS}:
            b = BAK_DIR / (Path(rel).name + ".pre096.bak")
            if b.exists():
                shutil.copy2(b, ROOT / rel); done.append(Path(rel).name)
        print(("✅ REVERTED: " + ", ".join(done)) if done else "❌ ABORT (nothing written): no .bak found")
        return

    file_src, err = build()
    if err:
        print("❌ ABORT (nothing written): " + err)
        return

    if mode == "--dry-run":
        print("🔍 3 anchors matched 1x | LoadLayoutDialog.tsx (x2), App.tsx (x1)")
        print("🔍 ✅ DRY RUN OK")
        return

    BAK_DIR.mkdir(parents=True, exist_ok=True)
    for rel in file_src:
        shutil.copy2(ROOT / rel, BAK_DIR / (Path(rel).name + ".pre096.bak"))
        (ROOT / rel).write_text(file_src[rel], encoding="utf-8")
    print("✅ APPLIED: startup_layout reads/writes /api/settings; shadow dropped from App.tsx + LoadLayoutDialog (%d files)" % len(file_src))

if __name__ == "__main__":
    main()
