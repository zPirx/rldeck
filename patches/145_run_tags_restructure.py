#!/usr/bin/env python3
"""145: RunDetailPanel - drop the redundant cut-off preset-path tag; render the run's metadata tags as chips instead."""
import sys, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RG = ROOT / "frontend" / "src" / "components" / "workshop" / "RunGallery.tsx"
BAK_DIR = ROOT / "docs" / ".bak"
BAK = BAK_DIR / "RunGallery.workshop.tsx.pre145.bak"
CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(m):
    print(f"{CROSS} ABORT (nothing written): {m}")
    sys.exit(1)

if REV:
    if not BAK.exists():
        abort("no .bak to revert")
    shutil.copy2(BAK, RG)
    print(f"{CHECK} REVERTED {RG.name} from {BAK.name}")
    sys.exit(0)

src = RG.read_text(encoding="utf-8")
if "(run as any).tags?.map" in src:
    abort("already applied")

# E1: remove the preset-path tag (with or without the 144 title attr)
pre = re.compile(r'\n\s*<span className="tag"[^>]*>\{run\.preset_name\}</span>')
if len(pre.findall(src)) != 1:
    abort(f"preset tag matched {len(pre.findall(src))}x (cat -A)")
src = pre.sub('', src, count=1)

# E2: render metadata tags as chips after the grid tag
A2 = '            <span className="tag">{run.grid_size}</span>'
if src.count(A2) != 1:
    abort(f"grid-tag anchor {src.count(A2)}x (cat -A)")
N2 = A2 + '\n            {(run as any).tags?.map((t: string) => <span className="tag" key={t} style={{ color: "var(--accent)", borderColor: "rgba(0,229,160,0.3)" }}>{t}</span>)}'
src = src.replace(A2, N2, 1)

if "{run.preset_name}</span>" in src: abort("preset tag not removed")
if "(run as any).tags?.map" not in src: abort("tag chips not added")

if DRY:
    print(f"{GLASS} DRY RUN OK - preset-path tag removed; metadata tags rendered as accent chips after grid")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(RG, BAK)
RG.write_text(src, encoding="utf-8")
print(f"{CHECK} APPLIED {RG.name}: dropped preset-path tag; metadata tags now shown as chips (.bak -> {BAK.name})")
