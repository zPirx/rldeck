#!/usr/bin/env python3
"""106: usePersistentState merges saved object values over initialValue defaults (no more undefined-on-new-field)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TGT = ROOT / "frontend" / "src" / "hooks" / "usePersistentState.ts"
BAKDIR = ROOT / "docs" / ".bak"
BAK = BAKDIR / "usePersistentState.ts.pre106.bak"

OLD = """  useEffect(() => {
    let alive = true;
    ensureLoaded().then(() => {
      if (alive && _cache && key in _cache) setState(_cache[key] as T);
    });
    const onChange = () => {
      if (_cache && key in _cache) setState(_cache[key] as T);
    };"""

NEW = """  useEffect(() => {
    let alive = true;
    // Merge saved OBJECT values over the defaults so a field added to initialValue
    // later is never undefined on an already-persisted blob (scalars pass through).
    const merge = (v: any): T =>
      initialValue && typeof initialValue === "object" && !Array.isArray(initialValue) &&
      v && typeof v === "object" && !Array.isArray(v)
        ? ({ ...(initialValue as any), ...v } as T)
        : (v as T);
    ensureLoaded().then(() => {
      if (alive && _cache && key in _cache) setState(merge(_cache[key]));
    });
    const onChange = () => {
      if (_cache && key in _cache) setState(merge(_cache[key]));
    };"""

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
    delta = out.count("\n") - src.count("\n")
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK: 1 anchor x1; object-merge guard added (+%d lines). TS checked by Vite." % delta); return

    BAKDIR.mkdir(parents=True, exist_ok=True)
    BAK.write_text(src, encoding="utf-8")
    TGT.write_text(out, encoding="utf-8")
    print("\u2705 APPLIED usePersistentState.ts: merge guard | .bak docs/.bak/%s | net %+d lines" % (BAK.name, delta))

if __name__ == "__main__":
    main()
