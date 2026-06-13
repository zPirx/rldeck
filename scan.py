#!/usr/bin/env python3
"""scan_structure.py — writes project file/folder tree to structure.txt"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT  = ROOT / "structure.txt"

TREE_EXCLUDES = [
    'tests', 'node_modules', 'target', 'dist', 'build', 'deployed', 'backups',
    '__pycache__', '.pytest_cache', '.git', '.vite', '.idea', '.vscode',
    'rl_core_files_', 'output', 'data/db', 'data/temp', 'workspace', 'legacy',
    'codedrop_backups', 'apps/tui', 'tui', 'apps/rldeck/ui/assets', '_claude_export'
]

def is_excluded(path: Path) -> bool:
    parts = path.relative_to(ROOT).parts
    rel   = str(path.relative_to(ROOT))
    for ex in TREE_EXCLUDES:
        if ex in parts:
            return True
        if rel.startswith(ex) or ("/" + ex + "/") in ("/" + rel + "/"):
            return True
    return False

def tree(path: Path, prefix: str = "") -> list[str]:
    lines = []
    try:
        children = sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower()))
    except PermissionError:
        return lines
    children = [c for c in children if not is_excluded(c)]
    for i, child in enumerate(children):
        connector = "└── " if i == len(children) - 1 else "├── "
        lines.append(f"{prefix}{connector}{child.name}{'/' if child.is_dir() else ''}")
        if child.is_dir():
            extension = "    " if i == len(children) - 1 else "│   "
            lines.extend(tree(child, prefix + extension))
    return lines

lines = [str(ROOT), *tree(ROOT)]
OUT.write_text("\n".join(lines), encoding="utf-8")
print(f"written to {OUT} ({len(lines)} lines)")
