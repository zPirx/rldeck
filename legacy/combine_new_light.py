import os
import io

# ─────────────────────────────────────────────────────────────────────────────
# rldeck — Compact Context Generator
# Produces _combined_codebase.txt for LLM session continuation.
#
# Philosophy: structure + key files only. Full source on demand.
# Target: ~3000-5000 lines, uploadable to any LLM context window.
# ─────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILENAME = "_combined_codebase.txt"

# ── Directories to completely skip ────────────────────────────────────────────
EXCLUDE_DIRS = {
    # TUI (obsolete display layer — logic replaced by WebUI)
    'apps/tui', 'tui', 'terminal',
    # Build/deps
    'node_modules', '__pycache__', '.pytest_cache', '.mypy_cache',
    '.ruff_cache', 'dist', 'build', 'htmlcov', 'target', '.git',
    # Data
    'output', 'data', 'workspace',
    # Legacy
    'legacy', 'codedrop_backups',
    # Vite build output
    'frontend/dist', 'frontend/.vite',
}

# ── Files to completely skip ───────────────────────────────────────────────────
EXCLUDE_FILES = {
    OUTPUT_FILENAME, os.path.basename(__file__),
    'Cargo.lock', 'package-lock.json', 'yarn.lock', 'package.json',
    '.gitignore', 'tensorboard_errors.log', 'metadata.db',
    # Obsolete TUI renderers
    'ascii_renderer.py', 'live_plotter_qt.py', 'metrics_plot.py',
    'image_view_widget.py', 'rich_log_panel.py', 'textual_log_panel.py',
    # Old scripts
    'diagnose_tb.py', 'list_files.py', 'readme_old.md',
    # Generated
    'vite.config.ts', 'tsconfig.json', 'tsconfig.node.json',
    'tailwind.config.js', 'postcss.config.js',
}

# ── Files to include IN FULL ───────────────────────────────────────────────────
# These are the files an LLM needs to understand the system deeply.
FULL_INCLUDE = {
    # WebSocket + metrics pipeline (most active bug area)
    'apps/rldeck/api/websockets/metrics_ws.py',
    'apps/rldeck/api/main.py',
    'apps/rldeck/api/services/training_manager.py',
    'apps/rldeck/api/routers/training.py',
    'apps/rldeck/api/routers/runs.py',
    # Training core
    'src/training/on_policy_trainer.py',
    'src/training/metrics_manager.py',
    'src/training/session_builder.py',
    'src/training/trainer.py',
    'src/training/frame_broadcaster.py',
    # Agent
    'src/agents/dqn/dqn_agent.py',
    # Frontend hooks (single source of truth)
    'frontend/src/hooks/useMetricsSocket.ts',
    'frontend/src/App.tsx',
    'frontend/src/hooks/useLayout.ts',
    # Key components
    'frontend/src/components/workshop/WorkshopTab.tsx',
    'frontend/src/components/workshop/MetricsPanel.tsx',
    'frontend/src/components/workshop/KpiStrip.tsx',
    'frontend/src/components/workshop/TuningPanel.tsx',
    'frontend/src/components/workshop/LogTerminal.tsx',
    'frontend/src/components/workshop/RunGallery.tsx',
    'frontend/src/components/workshop/LiveVideoPanel.tsx',
    'frontend/src/components/workshop/PresetManager.tsx',
    # Config
    'src/core/run_config.py',
}

# ── Files to include as SIGNATURES ONLY (class/function names, no body) ────────
SIG_INCLUDE_DIRS = {
    'src/core',
    'src/models',
    'src/engine/environments',
    'src/engine/rulesets/snake',
}

# ── CSS: summary only (too large) ─────────────────────────────────────────────
CSS_SUMMARY_FILES = {
    'frontend/src/index.css',
}

MAX_FULL_BYTES = 80_000   # 80KB max per full file
MAX_SIG_BYTES  = 200_000  # skip sig extraction if file > 200KB


def is_excluded(path: str, root: str) -> bool:
    rel = os.path.relpath(path, root).replace('\\', '/')
    name = os.path.basename(path)
    if name in EXCLUDE_FILES or name.startswith('.'):
        return True
    for ex in EXCLUDE_DIRS:
        if rel == ex or rel.startswith(ex + '/') or ('/' + ex + '/') in rel or rel.startswith(ex.split('/')[-1] + '/'):
            return True
    return False


def extract_signatures(content: str, ext: str) -> str:
    """Extract class/function signatures from Python or TS files."""
    lines = content.splitlines()
    out = []
    if ext == '.py':
        for line in lines:
            stripped = line.strip()
            if (stripped.startswith('class ') or
                stripped.startswith('def ') or
                stripped.startswith('async def ') or
                (stripped.startswith('@') and not stripped.startswith('@property'))):
                out.append(line.rstrip())
    elif ext in ('.ts', '.tsx'):
        for line in lines:
            stripped = line.strip()
            if (stripped.startswith('export ') or
                stripped.startswith('interface ') or
                stripped.startswith('type ') or
                stripped.startswith('function ') or
                stripped.startswith('const ') and '=>' in stripped):
                out.append(line.rstrip())
    return '\n'.join(out) if out else content[:500]


def css_summary(content: str) -> str:
    """Extract CSS variable definitions and class names only."""
    lines = content.splitlines()
    out = []
    for line in lines:
        s = line.strip()
        if s.startswith('--') or (s.startswith('.') and '{' in s) or s.startswith(':root'):
            out.append(s[:100])
    return f"[CSS SUMMARY — {len(lines)} lines total]\n" + '\n'.join(out[:80])


def print_tree(root: str, max_depth: int = 5) -> str:
    """Compact directory tree showing only relevant files."""
    all_ext = {'.py', '.ts', '.tsx', '.css', '.yaml', '.rs', '.md', '.toml'}
    lines = [os.path.basename(root) + '/']

    def _walk(path: str, prefix: str, depth: int):
        if depth > max_depth:
            return
        try:
            entries = sorted(os.scandir(path), key=lambda e: (not e.is_dir(), e.name))
        except PermissionError:
            return
        entries = [e for e in entries
                   if not e.name.startswith('.')
                   and not is_excluded(e.path, root)
                   and (e.is_dir() or os.path.splitext(e.name)[1] in all_ext)]
        for i, e in enumerate(entries):
            last = i == len(entries) - 1
            lines.append(f"{prefix}{'└── ' if last else '├── '}{e.name}{'/' if e.is_dir() else ''}")
            if e.is_dir():
                _walk(e.path, prefix + ('    ' if last else '│   '), depth + 1)

    _walk(root, '', 1)
    return '\n'.join(lines)


def read_file(path: str) -> str | None:
    try:
        return io.open(path, encoding='utf-8').read()
    except Exception:
        return None


def build_context(root: str) -> str:
    sections = []

    # ── Header ────────────────────────────────────────────────────────────────
    sections.append("""\
rldeck — LLM Session Context
═════════════════════════════════════════════════════════════════════════════

SYSTEM OVERVIEW
  Snake reinforcement learning platform.
  Rust game engine (PyO3) + Python training (TF/Keras) + FastAPI + React WebUI.
  Phase 2: TUI fully replaced by WebUI. Old TUI files excluded from this dump.

WEBSOCKET MESSAGE TYPES (single /ws/metrics endpoint)
  {"type": "metrics",  ...payload}   Every episode — all KPI values
  {"type": "logs",     "lines":[]}   Every episode — formatted log strings
  {"type": "status",   ...}          On state change only — running/idle
  {"type": "config",   ...}          Once at run start — static hyperparams
  {"type": "frame",    "frame":""}   ~8fps — base64 JPEG for live video panel
  {"type": "run_name", "run_name"}"  After session_builder resolves folder name

FRONTEND DATA FLOW
  useMetricsSocket() → { latest, chartData, logs, status, runConfig, liveFrame }
    ↓ props
  WorkshopTab → KpiStrip, MetricsPanel, TuningPanel, LogTerminal,
                PresetManager, RunGallery, LiveVideoPanel, AutopilotPanel

TRAINING DATA FLOW
  trainer subprocess
    → QueueMetricsBroadcaster.send({"type":"metrics", ...})
    → multiprocessing.Queue (metrics_queue)
    → metrics_bridge_task() [asyncio, 250ms poll]
    → WebSocket broadcast → useMetricsSocket()

KEY BUGS / KNOWN ISSUES (as of last session)
  • Live Tuning values: config broadcast fires once at trainer __init__
    via self.metrics_broadcaster.send({"type":"config", **run_config_dict})
    Frontend caches in runConfig state via useMetricsSocket "config" case
  • Quick Params: PATCH /api/train/presets/{name}/quick-params writes to YAML
    before start — KEY_MAP in training.py maps simple names to YAML paths
  • Video streaming: FrameBroadcaster in src/training/frame_broadcaster.py
    SDL_VIDEODRIVER=dummy set in session_builder for headless rendering
  • active_run_name: set from metrics_queue run_name message (actual folder)
    not from RunConfig (which has no uuid yet at that point)
""")

    # ── Directory tree ─────────────────────────────────────────────────────────
    sections.append("═" * 80 + "\nPROJECT STRUCTURE\n" + "═" * 80)
    sections.append(print_tree(root))

    # ── Full files ─────────────────────────────────────────────────────────────
    sections.append("\n" + "═" * 80 + "\nFULL FILE CONTENTS\n" + "═" * 80)
    included = 0
    for rel in sorted(FULL_INCLUDE):
        abs_path = os.path.join(root, rel)
        if not os.path.exists(abs_path):
            sections.append(f"\n[MISSING: {rel}]")
            continue
        if os.path.getsize(abs_path) > MAX_FULL_BYTES:
            sections.append(f"\n[TOO LARGE — SKIPPED: {rel}]")
            continue
        content = read_file(abs_path)
        if content is None:
            continue
        sections.append(f"\n{'─'*80}\nFILE: {rel}\n{'─'*80}\n{content}")
        included += 1

    # ── CSS summary ────────────────────────────────────────────────────────────
    for rel in CSS_SUMMARY_FILES:
        abs_path = os.path.join(root, rel)
        if os.path.exists(abs_path):
            content = read_file(abs_path)
            if content:
                sections.append(f"\n{'─'*80}\nFILE: {rel} (summary)\n{'─'*80}\n{css_summary(content)}")

    # ── Signatures for supporting files ───────────────────────────────────────
    sections.append("\n" + "═" * 80 + "\nSIGNATURES (supporting files)\n" + "═" * 80)
    for dirpath, dirnames, filenames in os.walk(root, topdown=True):
        rel_dir = os.path.relpath(dirpath, root).replace('\\', '/')
        dirnames[:] = [d for d in dirnames if not is_excluded(os.path.join(dirpath, d), root)]
        # Check if this dir matches a sig-include dir
        in_sig_dir = any(rel_dir == d or rel_dir.startswith(d + '/') for d in SIG_INCLUDE_DIRS)
        if not in_sig_dir:
            continue
        for fname in sorted(filenames):
            ext = os.path.splitext(fname)[1]
            if ext not in ('.py', '.ts', '.tsx') or fname in EXCLUDE_FILES:
                continue
            abs_path = os.path.join(dirpath, fname)
            rel = os.path.relpath(abs_path, root).replace('\\', '/')
            if rel.replace('\\', '/') in FULL_INCLUDE:
                continue  # Already included in full
            if os.path.getsize(abs_path) > MAX_SIG_BYTES:
                continue
            content = read_file(abs_path)
            if not content:
                continue
            sigs = extract_signatures(content, ext)
            if sigs:
                sections.append(f"\n{'─'*40}\nSIGS: {rel}\n{'─'*40}\n{sigs}")

    return '\n'.join(sections)


if __name__ == '__main__':
    print('Building compact context...')
    context = build_context(PROJECT_ROOT)
    out = os.path.join(PROJECT_ROOT, OUTPUT_FILENAME)
    io.open(out, 'w', encoding='utf-8').write(context)
    lines = context.count('\n')
    kb = os.path.getsize(out) / 1024
    print(f'✓ {OUTPUT_FILENAME}: {lines:,} lines, {kb:.0f}KB')
