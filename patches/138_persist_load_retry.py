#!/usr/bin/env python3
"""138: usePersistentState - retry a failed /api/settings GET instead of locking empty defaults; fixes reboot reset of sections + LLM model + serverlog when the backend is not ready yet."""
import sys, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "frontend" / "src" / "hooks" / "usePersistentState.ts"
BAK_DIR = ROOT / "docs" / ".bak"
BAK = BAK_DIR / "usePersistentState.ts.pre138.bak"
CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(m):
    print(f"{CROSS} ABORT (nothing written): {m}")
    sys.exit(1)

if REV:
    if not BAK.exists():
        abort("no .bak to revert")
    shutil.copy2(BAK, TARGET)
    print(f"{CHECK} REVERTED {TARGET.name} from {BAK.name}")
    sys.exit(0)

if not TARGET.exists():
    abort(f"{TARGET} not found")
src = TARGET.read_text(encoding="utf-8")

if "_attempts" in src:
    abort("already applied (_attempts present)")

E1 = "let _putTimer: any = null;"
if src.count(E1) != 1:
    abort(f"E1 anchor count {src.count(E1)} != 1")
src2 = src.replace(E1, E1 + "\nlet _attempts = 0;", 1)

cat_re = re.compile(
    r"\.catch\(\(\)\s*=>\s*\{\s*"
    r"_cache\s*=\s*\{\s*\.\.\._pending\s*\}\s*;\s*"
    r"_loaded\s*=\s*true\s*;\s*"
    r"\}\)\s*;"
)
hits = cat_re.findall(src2)
if len(hits) != 1:
    abort(f"E2 catch matched {len(hits)}x (want 1; run cat -A on the file)")

new_catch = (
    ".catch(() => {\n"
    "        // patch138: do NOT lock empty defaults on a failed load. On OS reboot\n"
    "        // the backend may not serve /api/settings yet; one failed GET would\n"
    "        // otherwise pin every key to its initialValue for the whole session\n"
    "        // (sections re-open, LLM model + serverlog reset). Bounded retry.\n"
    "        _inflight = null;\n"
    "        if (_attempts++ < 12) {\n"
    "          setTimeout(() => { ensureLoaded(); }, 700);\n"
    "        } else {\n"
    "          _cache = { ..._pending };\n"
    "          _loaded = true;\n"
    "        }\n"
    "      });"
)
src3 = cat_re.sub(lambda _m: new_catch, src2, count=1)

if "_attempts++ < 12" not in src3 or "setTimeout(() => { ensureLoaded(); }, 700)" not in src3:
    abort("post-edit sanity failed")

if DRY:
    print(f"{GLASS} DRY RUN OK - E1 +_attempts and E2 catch-retry matched 1x each; "
          f"failed load now retries ~8s instead of locking defaults")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(TARGET, BAK)
TARGET.write_text(src3, encoding="utf-8")
print(f"{CHECK} APPLIED {TARGET.name}: failed /api/settings load now retries (bounded) "
      f"instead of locking empty defaults (.bak -> {BAK.name})")
