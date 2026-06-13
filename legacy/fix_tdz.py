import re, sys
from pathlib import Path

def find_root():
    p = Path.cwd()
    for _ in range(8):
        if (p / "frontend" / "src").exists(): return p
        p = p.parent
    return None

ROOT = find_root()
if not ROOT:
    print("ERROR: cannot find rldeck root"); sys.exit(1)

wt_file = ROOT / "frontend" / "src" / "components" / "workshop" / "WorkshopTab.tsx"
wt_text = wt_file.read_text(encoding="utf-8")

# 1. Remove the improperly placed activeGame declaration
wt_text = re.sub(r'^[ \t]*const activeGame = .*?;\n', '', wt_text, flags=re.MULTILINE)

# 2. Insert it safely *after* studioState is initialized
target = 'const studioState = useStudioState(layout.selectedPreset);'
replacement = target + '\n  const activeGame = studioState.yaml ? (studioState.yaml.match(/game_name:\\s*["\']?(.*?)["\']?(?:\\s|$)/)?.[1] || "snake").toLowerCase() : "snake";'

wt_text = wt_text.replace(target, replacement)
wt_file.write_text(wt_text, encoding="utf-8")

print("Fixed WorkshopTab.tsx: Moved activeGame declaration AFTER studioState.")
