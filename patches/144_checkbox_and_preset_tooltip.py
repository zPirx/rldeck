#!/usr/bin/env python3
"""144: dark-theme the run-list checkboxes (.rt-checkbox); add full-path tooltip to the truncated preset tag in RunDetailPanel."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "frontend" / "src" / "index.css"
RG = ROOT / "frontend" / "src" / "components" / "workshop" / "RunGallery.tsx"
BAK_DIR = ROOT / "docs" / ".bak"
BAK_CSS = BAK_DIR / "index.css.pre144.bak"
BAK_RG = BAK_DIR / "RunGallery.workshop.tsx.pre144.bak"
CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(m):
    print(f"{CROSS} ABORT (nothing written): {m}")
    sys.exit(1)

if REV:
    n = 0
    for bak, tgt in ((BAK_CSS, CSS), (BAK_RG, RG)):
        if bak.exists():
            shutil.copy2(bak, tgt); n += 1
    print(f"{CHECK} REVERTED {n} file(s)" if n else f"{CROSS} no .bak")
    sys.exit(0 if n else 1)

css = CSS.read_text(encoding="utf-8")
rg = RG.read_text(encoding="utf-8")
if "appearance: none; -webkit-appearance: none; width: 12px" in css:
    abort("already applied")

A_CSS = ".rt-checkbox  { width: 12px; height: 12px; cursor: pointer; accent-color: var(--accent); border: 1px solid var(--border2); }"
if css.count(A_CSS) != 1: abort(f"CSS anchor {css.count(A_CSS)}x (cat -A)")
N_CSS = (
    ".rt-checkbox  { appearance: none; -webkit-appearance: none; width: 12px; height: 12px; cursor: pointer; background: var(--surface2); border: 1px solid var(--border2); border-radius: 3px; position: relative; flex-shrink: 0; }\n"
    ".rt-checkbox:checked { background: var(--accent); border-color: var(--accent); }\n"
    ".rt-checkbox:checked::after { content: \"\"; position: absolute; left: 3px; top: 1px; width: 3px; height: 6px; border: solid var(--bg, #0b0f12); border-width: 0 2px 2px 0; transform: rotate(45deg); }"
)
css = css.replace(A_CSS, N_CSS, 1)

A_RG = '<span className="tag" style={{ maxWidth: 120, overflow: "hidden", textOverflow: "ellipsis" }}>{run.preset_name}</span>'
if rg.count(A_RG) != 1: abort(f"RG preset-tag anchor {rg.count(A_RG)}x (cat -A)")
N_RG = '<span className="tag" title={run.preset_name} style={{ maxWidth: 120, overflow: "hidden", textOverflow: "ellipsis" }}>{run.preset_name}</span>'
rg = rg.replace(A_RG, N_RG, 1)

if "appearance: none" not in css: abort("checkbox css not applied")
if "title={run.preset_name} style" not in rg: abort("preset tooltip not applied")

if DRY:
    print(f"{GLASS} DRY RUN OK - dark .rt-checkbox (appearance:none + accent-checked + checkmark); preset tag gains full-path tooltip")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(CSS, BAK_CSS); shutil.copy2(RG, BAK_RG)
CSS.write_text(css, encoding="utf-8")
RG.write_text(rg, encoding="utf-8")
print(f"{CHECK} APPLIED: dark-themed run checkboxes + full preset path tooltip (.bak x2)")
