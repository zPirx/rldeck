import os
import io
from collections import defaultdict

# ─────────────────────────────────────────────────────────────────────────────
# rldeck — Codebase Aggregator
# Produces a single _combined_codebase.txt for LLM context continuation.
#
# Strategy:
#   • Include all Python, Rust, TypeScript/React, YAML configs
#   • Exclude: obsolete TUI display code, compiled artifacts, data files
#   • Keep TUI LOGIC (arena, process manager) — still useful as reference
#   • Exclude TUI RENDERING (ASCII, Qt, image widgets) — truly obsolete
# ─────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILENAME = "_combined_codebase.txt"

FILE_GROUPS = {
    "DOCS":   {'.md'},
    "CONFIG": {'.toml', '.yaml', '.json', '.ini'},
    "RUST":   {'.rs'},
    "PYTHON": {'.py'},
    "WEB":    {'.tsx', '.ts', '.css', '.html'},
}

EXCLUDE_DIRS = {
    # Build artifacts
    'node_modules', '__pycache__', '.pytest_cache', '.mypy_cache',
    '.ruff_cache', 'dist', 'build', 'htmlcov', 'target', '.git',
    # Data / output (large, not code)
    'output', 'data/db', 'data/temp', 'workspace/sessions',
    # Legacy
    'legacy', 'codedrop_backups',
    # Vite build output
    'frontend/dist',
}

EXCLUDE_FILES = {
    OUTPUT_FILENAME,
    os.path.basename(__file__),
    # Dependency locks (not useful for LLM context)
    'Cargo.lock', 'package-lock.json', 'yarn.lock',
    # Infra noise
    '.gitignore', '.pre-commit-config.yaml',
    'tensorboard_errors.log', 'metadata.db',
    # Obsolete TUI RENDERING — excluded (logic kept)
    'ascii_renderer.py',        # Pure TUI display
    'live_plotter_qt.py',       # Qt plotter — dead
    'metrics_plot.py',          # Old UDP plotter
    'image_view_widget.py',     # Terminal image widget
    'rich_log_panel.py',        # Rich TUI panel
    'textual_log_panel.py',     # Textual TUI panel
    # Old scripts
    'diagnose_tb.py',
    'list_files.py',
    'readme_old.md',
    # Vite internals
    'vite.config.ts.timestamp',
}

# File size limit — skip giant generated files
MAX_FILE_BYTES = 500_000  # 500KB

# Priority order for reading (most important first)
EXT_PRIORITY = [
    '.md',    # Docs first — give LLM context
    '.toml',  # Project config
    '.yaml',  # Presets and configs
    '.rs',    # Rust engine
    '.py',    # Python backend + training
    '.tsx',   # React components
    '.ts',    # TypeScript hooks/types
    '.css',   # Styles
    '.html',  # Templates
    '.json',  # Package files etc
]

# ── Helpers ────────────────────────────────────────────────────────────────────

def is_excluded_dir(dir_name: str, dir_path: str, root: str) -> bool:
    if dir_name.startswith('.'):
        return True
    if dir_name in EXCLUDE_DIRS:
        return True
    rel = os.path.relpath(dir_path, root).replace('\\', '/')
    for ex in EXCLUDE_DIRS:
        if rel == ex or rel.startswith(ex + '/') or rel.endswith('/' + ex):
            return True
    return False


def ext_sort_key(path: str) -> int:
    ext = os.path.splitext(path)[1]
    try:
        return EXT_PRIORITY.index(ext)
    except ValueError:
        return len(EXT_PRIORITY)


def aggregate(root: str) -> tuple[str, dict]:
    all_extensions = {ext for group in FILE_GROUPS.values() for ext in group}
    collected: list[str] = []
    stats: dict[str, int] = defaultdict(int)

    for dirpath, dirnames, filenames in os.walk(root, topdown=True):
        # Prune excluded dirs in-place (prevents os.walk descending into them)
        dirnames[:] = [
            d for d in dirnames
            if not is_excluded_dir(d, os.path.join(dirpath, d), root)
        ]

        for filename in filenames:
            if filename in EXCLUDE_FILES or filename.startswith('.'):
                continue
            ext = os.path.splitext(filename)[1]
            if ext not in all_extensions:
                continue
            full_path = os.path.join(dirpath, filename)
            if os.path.getsize(full_path) > MAX_FILE_BYTES:
                print(f"  SKIP (too large): {os.path.relpath(full_path, root)}")
                continue
            collected.append(full_path)

    # Sort by priority then path
    collected.sort(key=lambda p: (ext_sort_key(p), p))

    chunks: list[str] = []
    for path in collected:
        rel = os.path.relpath(path, root).replace('\\', '/')
        ext = os.path.splitext(path)[1]
        try:
            content = io.open(path, encoding='utf-8').read()
        except Exception as e:
            print(f"  SKIP (read error): {rel} — {e}")
            continue

        # Find which group this belongs to
        group = next(
            (name for name, exts in FILE_GROUPS.items() if ext in exts),
            "OTHER"
        )
        stats[group] += 1

        header = (
            f"\n\n{'═' * 80}\n"
            f"FILE: {rel}\n"
            f"{'═' * 80}\n"
        )
        chunks.append(header + content)

    return "".join(chunks), dict(stats)


# ── Directory tree (for structural overview) ───────────────────────────────────

def print_tree(root: str, max_depth: int = 4) -> str:
    lines = [f"{os.path.basename(root)}/"]
    all_extensions = {ext for group in FILE_GROUPS.values() for ext in group}

    def _walk(path: str, prefix: str, depth: int):
        if depth > max_depth:
            return
        try:
            entries = sorted(os.scandir(path), key=lambda e: (not e.is_dir(), e.name))
        except PermissionError:
            return
        entries = [
            e for e in entries
            if not e.name.startswith('.')
            and not (e.is_dir() and is_excluded_dir(e.name, e.path, root))
            and not (e.is_file() and e.name in EXCLUDE_FILES)
            and not (e.is_file() and os.path.getsize(e.path) > MAX_FILE_BYTES)
            and (e.is_dir() or os.path.splitext(e.name)[1] in all_extensions)
        ]
        for i, entry in enumerate(entries):
            is_last = i == len(entries) - 1
            connector = "└── " if is_last else "├── "
            lines.append(f"{prefix}{connector}{entry.name}{'/' if entry.is_dir() else ''}")
            if entry.is_dir():
                extension = "    " if is_last else "│   "
                _walk(entry.path, prefix + extension, depth + 1)

    _walk(root, "", 1)
    return "\n".join(lines)


# ── Main ────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print(f"Aggregating rldeck codebase from: {PROJECT_ROOT}")
    print()

    # Directory tree first
    tree = print_tree(PROJECT_ROOT)
    tree_section = (
        f"{'═' * 80}\n"
        f"PROJECT STRUCTURE\n"
        f"{'═' * 80}\n"
        f"{tree}\n"
    )

    # File contents
    content, stats = aggregate(PROJECT_ROOT)

    # Session context header
    header = (
        "rldeck — Combined Codebase\n"
        "Generated for LLM context continuation.\n\n"
        "PROJECT SUMMARY:\n"
        "  • Snake RL training system\n"
        "  • Rust engine (PyO3) + Python training (TF/Keras) + FastAPI WebUI\n"
        "  • Phase 2: TUI → WebUI migration (React + Vite + Recharts)\n"
        "  • WebSocket metrics streaming, live video panel, run gallery\n\n"
        "ARCHITECTURE:\n"
        "  src/                    Python training core\n"
        "    agents/               DQN, Rainbow, MADDPG agents\n"
        "    training/             Trainer, session builder, metrics manager\n"
        "    engine/               GridWorld env, Snake ruleset, renderer\n"
        "    models/               Model factory, builders, registry\n"
        "    core/                 Base classes, run config, registries\n"
        "  apps/rldeck/api/        FastAPI backend\n"
        "    routers/              training, runs, presets, llm endpoints\n"
        "    services/             training_manager, tensorboard_manager\n"
        "    websockets/           metrics_ws (metrics + logs + frames)\n"
        "  frontend/src/           React WebUI\n"
        "    hooks/                useMetricsSocket (single WS source of truth)\n"
        "    components/workshop/  KpiStrip, MetricsPanel, TuningPanel,\n"
        "                          PresetManager, RunGallery, LiveVideoPanel,\n"
        "                          LogTerminal, AutopilotPanel, WorkshopTab\n"
        "  presets/                YAML training presets\n"
        "  src/training/frame_broadcaster.py  Live video frame streaming\n\n"
        "KEY WEBSOCKET MESSAGE TYPES:\n"
        '  {"type": "metrics",  ...}    Every episode — KPI + chart data\n'
        '  {"type": "logs",     ...}    Every episode — formatted log lines\n'
        '  {"type": "status",   ...}    On state change — running/idle\n'
        '  {"type": "config",   ...}    Once at run start — static hyperparams\n'
        '  {"type": "frame",    ...}    ~8fps — base64 JPEG for live video\n\n"'
        f"FILES INCLUDED:\n"
    )

    for group, count in sorted(stats.items()):
        header += f"  {group}: {count} files\n"
    header += "\n"

    output = header + tree_section + content

    out_path = os.path.join(PROJECT_ROOT, OUTPUT_FILENAME)
    with io.open(out_path, 'w', encoding='utf-8') as f:
        f.write(output)

    total = sum(stats.values())
    size_kb = os.path.getsize(out_path) / 1024
    print(f"\n✓ Done — {total} files, {size_kb:.0f}KB → {OUTPUT_FILENAME}")
    for group, count in sorted(stats.items()):
        print(f"  {group:8s} {count:3d} files")
