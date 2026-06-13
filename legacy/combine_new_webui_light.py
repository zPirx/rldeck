import os
import io
import math
from collections import defaultdict

# ── CONFIGURATION ────────────────────────────────────────────────────────────
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILENAME = "_combined_codebase.txt"

# Safety limits to prevent breaking LLM context or editors
MAX_LINE_LENGTH = 1000  # Skip files with lines longer than this (likely minified/data)
MAX_FILE_SIZE = 150_000 # Skip files larger than 150KB (keeps context window usable)

# Code extensions to include
INCLUDE_EXTENSIONS = {'.py', '.rs', '.tsx', '.ts', '.css', '.yaml', '.toml', '.md'}

# Folders to skip entirely
EXCLUDE_DIRS = {
    # Original excludes
    'tests', 'node_modules', 'target', 'dist', 'build', 'deployed', 'backups',
    '__pycache__', '.pytest_cache', '.git', '.vite', '.idea', '.vscode', 'rl_core_files_',
    'output', 'data', 'workspace', 'legacy', 'codedrop_backups',
    'apps/tui', 'tui', 'apps/rldeck/ui/assets', '_claude_export',

    # ── ADDED FOR WEB UI FOCUS ──

    'definitions',    # Skips the massive folder of YAML definition files
    'presets',        # Skips the YAML user presets
    'tools'           # Skips miscellaneous internal tools
}

# Specific files to skip
EXCLUDE_FILES = {
    OUTPUT_FILENAME, os.path.basename(__file__),
    'combine_new_full.py', 'combine_new_yaml_json.py', 'combine_phase2.py', 'autopilot.py', 'autopilot_manager.py',
    'export_claude.py', 'fix.py', 'diagnose_tb.py', 'list_files.py', 'combine_rust_core.py', 'combine_rust_core_txt.py', 'copy_core_files_to_folder.py',
    'Cargo.lock', 'package-lock.json', 'yarn.lock', '.gitignore', 'copy_core_files_to_txt.py', 'copy_webui_core_txt.py', 'prompt_templates.py', 'preset_generator.py',
    'python_env.rs', 'howto_rldeck.md', 'readme.md', 'llama_cpp_adapter.py', 'llm_connector.py',
    'ascii_renderer.py', 'live_plotter_qt.py', 'readme_old.md', 'metrics_plot.py',
    'image_view_widget.py', 'rich_log_panel.py', 'textual_log_panel.py'
}

EXT_PRIORITY = ['.md', '.toml', '.yaml', '.rs', '.py', '.ts', '.css']

# ── HELPERS ──────────────────────────────────────────────────────────────────

def rel(path):
    return os.path.relpath(path, PROJECT_ROOT).replace('\\', '/')

def get_ext_key(path):
    ext = os.path.splitext(path)[1]
    try:
        return EXT_PRIORITY.index(ext)
    except ValueError:
        return len(EXT_PRIORITY)

# ── CORE LOGIC ──────────────────────────────────────────────────────────────

def print_tree(max_depth=6):
    tree_lines = [os.path.basename(PROJECT_ROOT) + '/']
    def walk(path, prefix, depth):
        if depth > max_depth: return
        try:
            entries = sorted(os.scandir(path), key=lambda e: (not e.is_dir(), e.name))
        except PermissionError: return

        valid_entries = []
        for e in entries:
            r_path = rel(e.path)
            if any(part in EXCLUDE_DIRS for part in r_path.split('/')): continue
            if e.name.startswith('.'): continue
            if e.name in EXCLUDE_FILES: continue
            if e.is_file() and os.path.splitext(e.name)[1] not in INCLUDE_EXTENSIONS: continue
            valid_entries.append(e)

        for i, e in enumerate(valid_entries):
            last = (i == len(valid_entries) - 1)
            connector = '└── ' if last else '├── '
            tree_lines.append(f"{prefix}{connector}{e.name}{'/' if e.is_dir() else ''}")
            if e.is_dir():
                walk(e.path, prefix + ('    ' if last else '│   '), depth + 1)
    walk(PROJECT_ROOT, '', 1)
    return '\n'.join(tree_lines)

if __name__ == '__main__':
    print('🚀 Analyzing Codebase...')

    successful_files = []
    skipped_files = [] # List of tuples: (path, reason)
    stats = defaultdict(int)
    total_chars = 0

    # 1. Collection Phase
    for root, dirs, filenames in os.walk(PROJECT_ROOT):
        # Prune excluded dirs in-place
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith('.')]

        for f in filenames:
            f_path = os.path.join(root, f)
            relative_path = rel(f_path)
            ext = os.path.splitext(f)[1]

            # Reason: Manual File Exclusion
            if f in EXCLUDE_FILES:
                skipped_files.append((relative_path, "In EXCLUDE_FILES list"))
                continue

            # Reason: Wrong Extension
            if ext not in INCLUDE_EXTENSIONS:
                continue # We don't log these to keep the skip-list relevant

            # Reason: File too large
            file_size = os.path.getsize(f_path)
            if file_size > MAX_FILE_SIZE:
                skipped_files.append((relative_path, f"Too large ({file_size//1024}KB)"))
                continue

            # Reason: Minified / Long Lines
            try:
                with io.open(f_path, 'r', encoding='utf-8') as f_obj:
                    lines = f_obj.readlines()
                    if any(len(l) > MAX_LINE_LENGTH for l in lines):
                        skipped_files.append((relative_path, "Contains lines > 1000 chars (Minified?)"))
                        continue

                    successful_files.append({
                        'path': relative_path,
                        'ext': ext,
                        'content': "".join(lines),
                        'chars': sum(len(l) for l in lines)
                    })
            except Exception as e:
                skipped_files.append((relative_path, f"Read Error: {e}"))

    # Sort files by extension priority
    successful_files.sort(key=lambda x: (get_ext_key(x['path']), x['path']))

    # 2. Calculation Phase
    for f in successful_files:
        stats[f['ext']] += 1
        total_chars += f['chars']

    # Token Estimation (Conservative 3.5 chars per token for code)
    est_tokens = math.ceil(total_chars / 3.5)

    # 3. Output Building
    final_output = []

    header = f"""\
rldeck — Source Code Context
═══════════════════════════════════════════════════════════════════════════════
METRICS:
  Added Files:      {len(successful_files)}
  Skipped Files:    {len(skipped_files)}
  Total Characters: {total_chars:,}
  EST. TOKENS:      ~{est_tokens:,}

EXCLUSIONS:
  Tests, Binary Data, Minified Assets, and Deprecated TUI logic.
═══════════════════════════════════════════════════════════════════════════════

FILES ADDED:
"""
    for f in successful_files:
        header += f"  [+] {f['path']} ({f['chars']:,} chars)\n"

    header += "\nFILES SKIPPED (REASONS):\n"
    for path, reason in skipped_files:
        header += f"  [-] {path} -- REASON: {reason}\n"

    header += f"\nPROJECT STRUCTURE:\n{print_tree()}\n"

    final_output.append(header)

    # Add File Contents
    for f in successful_files:
        final_output.append(f"\n\n{'═'*80}\nFILE: {f['path']}\n{'═'*80}\n{f['content']}")

    # Write to disk
    with io.open(os.path.join(PROJECT_ROOT, OUTPUT_FILENAME), 'w', encoding='utf-8') as f_out:
        f_out.write('\n'.join(final_output))

    print("-" * 40)
    print(f"✅ Success! Created {OUTPUT_FILENAME}")
    print(f"📊 Files Added:   {len(successful_files)}")
    print(f"📊 Est. Tokens:   {est_tokens:,}")
    print(f"⚠️  Files Skipped: {len(skipped_files)}")
    print("-" * 40)
