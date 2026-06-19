#!/usr/bin/env python3
"""110: usePersistentState PUTs only accumulated deltas (_pending), not the whole _cache; restores on failure."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "hooks" / "usePersistentState.ts"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "usePersistentState.ts.pre110.bak"

OLD = '''function schedulePut(): void {
  if (!_loaded || !_cache) return;
  if (_putTimer) clearTimeout(_putTimer);
  _putTimer = setTimeout(() => {
    fetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(_cache),
    }).catch(() => {});
  }, 400);
}'''

NEW = '''function schedulePut(): void {
  if (!_loaded) return;
  if (_putTimer) clearTimeout(_putTimer);
  _putTimer = setTimeout(() => {
    // PUT only the accumulated deltas; the backend deep-merges, so this writer
    // never clobbers keys it did not touch. Restore pending on failure.
    const delta = { ..._pending };
    if (!Object.keys(delta).length) return;
    for (const k of Object.keys(delta)) delete _pending[k];
    fetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(delta),
    }).catch(() => { Object.assign(_pending, delta); });
  }, 400);
}'''

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "--apply"
    if mode == "--revert":
        if not BAK.exists():
            print("\u274c ABORT (nothing written): no .bak at %s" % BAK); return
        TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
        print("\u2705 REVERTED usePersistentState.ts from %s" % BAK.name); return
    src = TGT.read_text(encoding="utf-8")
    n = src.count(OLD)
    if n != 1:
        print("\u274c ABORT (nothing written): anchor count=%d (expected 1)" % n); return
    out = src.replace(OLD, NEW, 1)
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 1 anchor x1; delta-PUT wired. TS checked by Vite."); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED usePersistentState.ts: delta-PUT | .bak docs/.bak/%s" % BAK.name)

if __name__ == "__main__":
    main()
