#!/usr/bin/env python3
"""111: SettingsTab Save PUTs only edited keys (dirty deltas), not the whole snapshot -> no cross-panel revert."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "components" / "SettingsTab.tsx"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "SettingsTab.tsx.pre111.bak"

OLD_SET = """  const set = useCallback((patch: Record<string, any>) => {
    setS(prev => ({ ...prev, ...patch }));
  }, []);"""

NEW_SET = """  const dirty = useRef<Record<string, any>>({});
  const set = useCallback((patch: Record<string, any>) => {
    Object.assign(dirty.current, patch);
    setS(prev => ({ ...prev, ...patch }));
  }, []);"""

OLD_SAVE = """  const handleSave = async () => {
    try {
      await fetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(s),
      });
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (e) {
      console.error("Failed to save settings", e);
    }
  };"""

NEW_SAVE = """  const handleSave = async () => {
    // PUT only the keys edited here (deltas); the backend deep-merges, so a Save
    // never reverts a key another panel changed since this tab mounted.
    const delta = { ...dirty.current };
    if (!Object.keys(delta).length) { setSaved(true); setTimeout(() => setSaved(false), 2000); return; }
    try {
      await fetch("/api/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(delta),
      });
      dirty.current = {};
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (e) {
      console.error("Failed to save settings", e);
    }
  };"""

EDITS = [(OLD_SET, NEW_SET), (OLD_SAVE, NEW_SAVE)]

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED SettingsTab.tsx from %s" % BAK.name); return
    src = TGT.read_text(encoding="utf-8")
    out = src
    for i, (old, new) in enumerate(EDITS, 1):
        n = out.count(old)
        if n != 1:
            print("\u274c ABORT (nothing written): edit %d anchor count=%d (expected 1)" % (i, n)); return
        out = out.replace(old, new, 1)
    delta = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 2/2 anchors x1; Save now delta-only (+%d lines). TS via Vite." % delta); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED SettingsTab.tsx: delta Save | .bak docs/.bak/%s | net %+d lines" % (BAK.name, delta))

if __name__ == "__main__":
    main()
