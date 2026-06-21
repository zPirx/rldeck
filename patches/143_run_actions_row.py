#!/usr/bin/env python3
"""143: RunDetailPanel - move action buttons to their own wrapping row below the run name+tags; keep close X top-right; no overlap on narrow panels."""
import sys, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "frontend" / "src" / "components" / "workshop" / "RunGallery.tsx"
BAK_DIR = ROOT / "docs" / ".bak"
BAK = BAK_DIR / "RunGallery.workshop.tsx.pre143.bak"
CHECK = "\u2705"; CROSS = "\u274c"; GLASS = "\U0001f50d"; X = "\u2715"; ELL = "\u2026"
DRY = "--dry-run" in sys.argv
REV = "--revert" in sys.argv

def abort(m):
    print(f"{CROSS} ABORT (nothing written): {m}")
    sys.exit(1)

if REV:
    if not BAK.exists():
        abort("no .bak to revert")
    shutil.copy2(BAK, F)
    print(f"{CHECK} REVERTED {F.name} from {BAK.name}")
    sys.exit(0)

src = F.read_text(encoding="utf-8")
if 'flexWrap: "wrap", gap: 4, marginTop: 6' in src:
    abort("already applied")

A1 = ('            <span className="tag" style={{ maxWidth: 120, overflow: "hidden", textOverflow: "ellipsis" }}>{run.preset_name}</span>\n'
      '          </div>\n'
      '        </div>\n'
      '        <div className="detail-actions-top">')
if src.count(A1) != 1:
    abort(f"Edit-A anchor {src.count(A1)}x (cat -A)")
N1 = ('            <span className="tag" style={{ maxWidth: 120, overflow: "hidden", textOverflow: "ellipsis" }}>{run.preset_name}</span>\n'
      '          </div>\n'
      '        </div>\n'
      f'        <button className="icon-btn" onClick={{onClose}} title="Close detail">{X}</button>\n'
      '      </div>\n'
      '\n'
      '      <div className="detail-actions-top" style={{ display: "flex", flexWrap: "wrap", gap: 4, marginTop: 6 }}>')
src = src.replace(A1, N1, 1)

A2 = (f'            <Trash2 size={{10}} /> {{deleting ? "Deleting{ELL}" : "Delete"}}\n'
      '          </button>\n'
      '          <div style={{ width: 1, height: 16, background: "var(--border)", margin: "0 4px" }} />\n'
      f'          <button className="icon-btn" onClick={{onClose}} title="Close detail">{X}</button>\n'
      '        </div>\n'
      '      </div>')
if src.count(A2) != 1:
    abort(f"Edit-B anchor {src.count(A2)}x (cat -A)")
N2 = (f'            <Trash2 size={{10}} /> {{deleting ? "Deleting{ELL}" : "Delete"}}\n'
      '          </button>\n'
      '        </div>')
src = src.replace(A2, N2, 1)

if DRY:
    print(f"{GLASS} DRY RUN OK - action buttons moved to a wrapping row below run name; X kept top-right; div balance preserved")
    sys.exit(0)

BAK_DIR.mkdir(parents=True, exist_ok=True)
shutil.copy2(F, BAK)
F.write_text(src, encoding="utf-8")
print(f"{CHECK} APPLIED {F.name}: action buttons now on their own wrapping row below the run name (no overlap on resize) (.bak -> {BAK.name})")
