import os
import io
import shutil

# ─────────────────────────────────────────────────────────────────────────────
# rldeck — Claude Project File Exporter
#
# Copies all relevant source files into a flat export folder.
# Filenames encode the original path using __ as separator.
# Also generates _FILE_STRUCTURE.md as a navigation map.
#
# Example:
#   src/training/metrics_manager.py
#   → export/src__training__metrics_manager.py
#
# Upload the entire export/ folder contents to your Claude project.
# ─────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
EXPORT_DIR   = os.path.join(PROJECT_ROOT, "_claude_export")

INCLUDE_EXTENSIONS = {'.py', '.rs', '.tsx', '.ts', '.css', '.yaml', '.toml', '.md'}

EXCLUDE_DIRS = {
    # TUI (old terminal UI — excluded, use _combined_tui.txt if needed)
    'apps/tui', 'apps/rldeck/tui', 'tui',
    # Build artifacts
    'node_modules', '__pycache__', '.pytest_cache', '.mypy_cache',
    '.ruff_cache', 'dist', 'build', 'htmlcov', 'target', '.git',
    # Data / output
    'output', 'data', 'workspace',
    # Legacy
    'legacy', 'codedrop_backups',
    # Vite
    'frontend/dist', 'frontend/.vite',
}

EXCLUDE_FILES = {
    os.path.basename(__file__),
    '_combined_codebase.txt', '_combined_tui.txt',
    '_combined_yaml_json.txt',
    'Cargo.lock', 'package-lock.json', 'yarn.lock',
    '.gitignore', 'tensorboard_errors.log', 'metadata.db',
    # Obsolete TUI renderers
    'ascii_renderer.py', 'live_plotter_qt.py', 'metrics_plot.py',
    'image_view_widget.py', 'rich_log_panel.py', 'textual_log_panel.py',
    # Noise
    'diagnose_tb.py', 'list_files.py', 'readme_old.md',
}

MAX_FILE_BYTES = 200_000  # 200KB — skip huge generated files

# ── TUI reference files ────────────────────────────────────────────────────────
# Old terminal UI — kept for reference (arena logic, steps/sec, etc.)
# Exported with tui__ prefix so they're visually grouped in Claude project.
TUI_DIRS = [
    'apps/tui',
    'apps/rldeck/tui',
]
TUI_EXTRA_FILES = [
    'ascii_renderer.py',
    'live_plotter_qt.py',
    'metrics_plot.py',
    'image_view_widget.py',
    'rich_log_panel.py',
    'textual_log_panel.py',
]


def rel(path):
    return os.path.relpath(path, PROJECT_ROOT).replace('\\', '/')


def is_excluded_dir(name, path):
    if name.startswith('.') or name in EXCLUDE_DIRS:
        return True
    r = rel(path)
    for ex in EXCLUDE_DIRS:
        if r == ex or r.startswith(ex + '/'):
            return True
    return False


def path_to_export_name(rel_path):
    """src/training/metrics_manager.py → src__training__metrics_manager.py"""
    return rel_path.replace('/', '__').replace('\\', '__')


def export_name_to_path(name):
    """src__training__metrics_manager.py → src/training/metrics_manager.py"""
    # Find the extension
    base, ext = os.path.splitext(name)
    return base.replace('__', '/') + ext


def collect_tui():
    """Collect old TUI files, returned with tui__ prefix for export name."""
    files = []
    seen = set()

    for tui_dir in TUI_DIRS:
        abs_dir = os.path.join(PROJECT_ROOT, tui_dir)
        if not os.path.exists(abs_dir):
            continue
        for dirpath, dirnames, filenames in os.walk(abs_dir):
            dirnames[:] = [d for d in dirnames
                          if not d.startswith('.') and d != '__pycache__']
            for fname in filenames:
                if fname.startswith('.'):
                    continue
                ext = os.path.splitext(fname)[1]
                if ext not in INCLUDE_EXTENSIONS:
                    continue
                fpath = os.path.join(dirpath, fname)
                if fpath not in seen and os.path.getsize(fpath) <= MAX_FILE_BYTES:
                    files.append(fpath)
                    seen.add(fpath)

    # Extra TUI files scattered in main codebase
    for dirpath, dirnames, filenames in os.walk(PROJECT_ROOT):
        dirnames[:] = [d for d in dirnames
                      if d not in ('__pycache__', 'node_modules', '.git', 'target')]
        for fname in filenames:
            if fname in TUI_EXTRA_FILES:
                fpath = os.path.join(dirpath, fname)
                if fpath not in seen and os.path.getsize(fpath) <= MAX_FILE_BYTES:
                    files.append(fpath)
                    seen.add(fpath)

    files.sort(key=lambda p: rel(p))
    return files


def collect():
    files = []
    for dirpath, dirnames, filenames in os.walk(PROJECT_ROOT, topdown=True):
        dirnames[:] = [
            d for d in dirnames
            if not is_excluded_dir(d, os.path.join(dirpath, d))
        ]
        for fname in filenames:
            if fname in EXCLUDE_FILES or fname.startswith('.'):
                continue
            ext = os.path.splitext(fname)[1]
            if ext not in INCLUDE_EXTENSIONS:
                continue
            fpath = os.path.join(dirpath, fname)
            size = os.path.getsize(fpath)
            if size > MAX_FILE_BYTES:
                print(f"  SKIP (>{MAX_FILE_BYTES//1000}KB): {rel(fpath)}")
                continue
            files.append(fpath)
    files.sort(key=lambda p: rel(p))
    return files


def build_tree(files):
    """Build a readable tree from the list of relative paths."""
    # Group by directory
    from collections import defaultdict
    dirs = defaultdict(list)
    for fpath in files:
        r = rel(fpath)
        d = os.path.dirname(r)
        dirs[d].append(os.path.basename(r))

    lines = []
    for d in sorted(dirs.keys()):
        depth = d.count('/') if d != '.' else 0
        indent = '  ' * depth
        folder = os.path.basename(d) if d != '.' else os.path.basename(PROJECT_ROOT)
        lines.append(f"{indent}{'└── ' if depth > 0 else ''}{folder}/")
        file_indent = '  ' * (depth + 1)
        for fname in sorted(dirs[d]):
            lines.append(f"{file_indent}├── {fname}")
    return '\n'.join(lines)


def write_structure_doc(files):
    tree = build_tree(files)

    content = f"""# rldeck — File Structure
*Auto-generated. Upload this alongside individual source files to Claude project.*

---

## How to use this Claude project

Each source file is uploaded individually with its path encoded in the filename:
- `src__training__metrics_manager.py` = `src/training/metrics_manager.py`
- `frontend__src__hooks__useMetricsSocket.ts` = `frontend/src/hooks/useMetricsSocket.ts`

Ask Claude: *"Read src__training__metrics_manager.py"* or just refer to files by their original path.

---

## Project Overview

**Stack:** Rust game engine (PyO3) + Python/TF training + FastAPI + React/Vite WebUI
**Phase:** 2 — TUI fully replaced by WebUI. Old TUI excluded from this export.
**DB:** `data/db/metadata.db` (sync: `curl http://localhost:8000/api/runs/sync`)

## WebSocket Message Types (`/ws/metrics`)

| Type | Frequency | Content |
|------|-----------|---------|
| `metrics` | Every episode | All KPI values, formatted_log_line |
| `logs` | Every episode | String array of log lines |
| `status` | On change only | running/idle, active_run name |
| `config` | Once at run start | Static hyperparams from run_config_dict |
| `frame` | ~8fps | base64 JPEG, env_idx tagged for vec_env |
| `run_name` | After session_builder | Actual output folder name |

## Frontend Data Flow

```
useMetricsSocket() → {{ latest, chartData, logs, status, runConfig, liveFrame }}
  ↓ props via WorkshopTab
  KpiStrip, MetricsPanel, TuningPanel, LogTerminal,
  PresetManager, RunGallery, LiveVideoPanel, AutopilotPanel
```

## Training Data Flow

```
trainer subprocess
  QueueMetricsBroadcaster.send({{type, ...data}})
    → multiprocessing.Queue
      → metrics_bridge_task() [250ms asyncio poll]
        → WebSocket broadcast
          → useMetricsSocket()
```

## Key Rules

- **CSS:** Never append to `index.css` — always replace the full file
- **WebSocket:** `useMetricsSocket()` is the ONLY WS connection — no secondary sockets
- **Run name:** Resolved by `session_builder`, sent via `run_name` queue message
- **Arch config:** `dqn_agent.py` looks up `arch_cfg` using original YAML key before resolved key

---

## File Structure ({len(files)} files + TUI reference)

Files prefixed with `tui__` are the old terminal UI — kept for reference only.
Useful when working on: arena mode, steps/sec logic, death ratio computation.



```
{tree}
```

---

## Known Issues (update as resolved)

- [ ] Live Tuning values not showing — `config` WS message not reaching TuningPanel
- [ ] Log lines duplicated — check single path: `logs` WS msg → useMetricsSocket → externalLogs prop → LogTerminal
- [ ] Log summary/raw toggle broken — filter logic not matching cleaned log strings
- [ ] Live video not streaming — pygame headless render returning None
- [ ] Quick Params not applied — editedValues not passed to onStartRun
- [ ] Active run not in gallery — depends on run_name fix
"""
    return content


if __name__ == '__main__':
    # Clean and recreate export dir
    if os.path.exists(EXPORT_DIR):
        shutil.rmtree(EXPORT_DIR)
    os.makedirs(EXPORT_DIR)

    files = collect()
    print(f"Exporting {len(files)} files to {EXPORT_DIR}/")

    # Copy files with encoded names
    skipped = []
    exported = []
    for fpath in files:
        r = rel(fpath)
        export_name = path_to_export_name(r)

        # Check for name collisions (different files that encode to same name)
        dest = os.path.join(EXPORT_DIR, export_name)
        if os.path.exists(dest):
            print(f"  COLLISION: {r} → {export_name}")
            skipped.append(r)
            continue

        shutil.copy2(fpath, dest)
        exported.append(r)

    # Export TUI files with tui__ prefix
    tui_files = collect_tui()
    tui_exported = 0
    for fpath in tui_files:
        r = rel(fpath)
        # Always prefix with tui__ so they group together
        export_name = "tui__" + os.path.basename(fpath)
        dest = os.path.join(EXPORT_DIR, export_name)
        # Handle name collision (two TUI files with same basename)
        if os.path.exists(dest):
            export_name = "tui__" + path_to_export_name(r)
            dest = os.path.join(EXPORT_DIR, export_name)
        shutil.copy2(fpath, dest)
        tui_exported += 1
    if tui_files:
        print(f"  + {tui_exported} TUI reference files (tui__ prefix)")
    else:
        print("  (no TUI files found — check TUI_DIRS paths)")

    # Write structure doc
    structure = write_structure_doc(files)
    struct_path = os.path.join(EXPORT_DIR, '_FILE_STRUCTURE.md')
    io.open(struct_path, 'w', encoding='utf-8').write(structure)

    # Write SESSION_HANDOFF.md if it exists
    handoff = os.path.join(PROJECT_ROOT, 'SESSION_HANDOFF.md')
    if os.path.exists(handoff):
        shutil.copy2(handoff, os.path.join(EXPORT_DIR, 'SESSION_HANDOFF.md'))
        print("  + SESSION_HANDOFF.md")

    # Write webui_test preset if exists
    test_preset = os.path.join(PROJECT_ROOT, 'presets', 'snake', 'single', 'webui_test_v1.yaml')
    if os.path.exists(test_preset):
        shutil.copy2(test_preset, os.path.join(EXPORT_DIR, 'presets__snake__single__webui_test_v1.yaml'))

    print(f"\n✓ Exported {len(exported)} files")
    if skipped:
        print(f"  Skipped (collision): {skipped}")

    total_kb = sum(
        os.path.getsize(os.path.join(EXPORT_DIR, f))
        for f in os.listdir(EXPORT_DIR)
    ) / 1024

    print(f"  Total size: {total_kb:.0f} KB")
    print(f"  Export dir: {EXPORT_DIR}/")
    print(f"\nUpload all files from {EXPORT_DIR}/ to your Claude project.")
    print("Start with _FILE_STRUCTURE.md and SESSION_HANDOFF.md pinned.")
