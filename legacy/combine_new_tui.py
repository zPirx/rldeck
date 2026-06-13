import os
import io

# ─────────────────────────────────────────────────────────────────────────────
# rldeck — TUI-only codebase aggregator
# Companion to combine_codebase.py — produces _combined_tui.txt
# containing ONLY the old TUI code for reference.
# ─────────────────────────────────────────────────────────────────────────────

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILENAME = "_combined_tui.txt"

INCLUDE_EXTENSIONS = {'.py', '.tcss', '.md', '.yaml'}

# Only walk these directories
TUI_DIRS = [
    'apps/tui',
    'apps/rldeck/tui',
]

# Also include these specific TUI-adjacent files from the main codebase
EXTRA_FILES = [
    'ascii_renderer.py',
    'live_plotter_qt.py',
    'metrics_plot.py',
    'image_view_widget.py',
    'rich_log_panel.py',
    'textual_log_panel.py',
]

EXCLUDE_FILES = {
    OUTPUT_FILENAME,
    os.path.basename(__file__),
    '__init__.py',
}

MAX_FILE_BYTES = 300_000


def rel(path):
    return os.path.relpath(path, PROJECT_ROOT).replace('\\', '/')


def collect():
    files = []
    seen = set()

    # Walk TUI directories
    for tui_dir in TUI_DIRS:
        abs_dir = os.path.join(PROJECT_ROOT, tui_dir)
        if not os.path.exists(abs_dir):
            continue
        for dirpath, dirnames, filenames in os.walk(abs_dir):
            dirnames[:] = [d for d in dirnames if not d.startswith('.') and d != '__pycache__']
            for fname in filenames:
                if fname in EXCLUDE_FILES or fname.startswith('.'):
                    continue
                if os.path.splitext(fname)[1] not in INCLUDE_EXTENSIONS:
                    continue
                fpath = os.path.join(dirpath, fname)
                if fpath not in seen and os.path.getsize(fpath) <= MAX_FILE_BYTES:
                    files.append(fpath)
                    seen.add(fpath)

    # Find extra TUI files anywhere in project
    for dirpath, dirnames, filenames in os.walk(PROJECT_ROOT):
        dirnames[:] = [d for d in dirnames if d not in ('__pycache__', 'node_modules', '.git', 'target')]
        for fname in filenames:
            if fname in EXTRA_FILES:
                fpath = os.path.join(dirpath, fname)
                if fpath not in seen and os.path.getsize(fpath) <= MAX_FILE_BYTES:
                    files.append(fpath)
                    seen.add(fpath)

    files.sort(key=lambda p: rel(p))
    return files


if __name__ == '__main__':
    files = collect()

    if not files:
        print("No TUI files found. Check that TUI_DIRS paths exist:")
        for d in TUI_DIRS:
            exists = os.path.exists(os.path.join(PROJECT_ROOT, d))
            print(f"  {d}: {'EXISTS' if exists else 'NOT FOUND'}")
        print("\nAlso searching for extra files:", EXTRA_FILES)
    else:
        print(f"Found {len(files)} TUI files")

    chunks = ["""\
rldeck — TUI Reference Code
═══════════════════════════════════════════════════════════════════════════════
This file contains the OLD terminal UI code for reference only.
The WebUI (Phase 2) replaces all of this.

Useful for:
  - Understanding arena mode logic (not yet in WebUI)
  - Steps/sec and death ratio computation (reference for WebUI KPI)
  - Process manager patterns (how training was orchestrated in TUI)
  - IPC message handling patterns

DO NOT reintroduce TUI dependencies into the WebUI codebase.
═══════════════════════════════════════════════════════════════════════════════
"""]

    for fpath in files:
        r = rel(fpath)
        try:
            content = io.open(fpath, encoding='utf-8').read()
        except Exception as e:
            chunks.append(f'\n[READ ERROR: {r} — {e}]')
            continue
        chunks.append(f"\n{'═'*80}\nFILE: {r}\n{'═'*80}\n{content}")
        print(f"  + {r}")

    output = '\n'.join(chunks)
    out_path = os.path.join(PROJECT_ROOT, OUTPUT_FILENAME)
    io.open(out_path, 'w', encoding='utf-8').write(output)

    lines = output.count('\n')
    kb = os.path.getsize(out_path) / 1024
    print(f'\n✓ {OUTPUT_FILENAME}: {lines:,} lines, {kb:.0f} KB')
    print('Upload alongside _combined_codebase.txt when TUI reference is needed.')
