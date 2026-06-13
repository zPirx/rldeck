import os
import io
from collections import defaultdict

# --- Configuration ---
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILENAME = "_combined_codebase.txt"

FILE_GROUPS = {
    "PYTHON": {'.py'},
    "RUST": {'.rs'},
    "WEB": {'.html', '.js', '.css', '.tsx', '.ts'}, # Added .html and frontend extensions
    "CONFIG": {'.yaml', '.json', '.toml', '.ini', '.tcss'},
    "DOCS": {'.md'}
}

EXCLUDE_DIRS = {
    'codedrop_backups',
    'venv',
    '.env',
    '.git',
    '__pycache__',
    '.pytest_cache',
    '.mypy_cache',
    '.ruff_cache',
    'dist',
    'build',
    'htmlcov',
    'output',
    'target',
    'legacy',
    'tests',
    'workspace/sessions',
    'data/db',    # <--- NEW: Exclude binary database folder
    'data/temp',  # <--- NEW: Exclude temp videos and logs
    'node_modules' # <--- NEW: Future proofing for React/Vue
}

EXCLUDE_FILES = {
    OUTPUT_FILENAME,
    os.path.basename(__file__),
    '.gitignore', '.pre-commit-config.yaml', 'Cargo.lock',
    'metadata.db', 'tensorboard_errors.log',
    # Migration Scripts (Exclude from core codebase view)
    'fix.py',
    'live_plotter_qt.py',      # Obsolete Qt Plotter
    'metrics_plot.py',         # Obsolete TUI Plotter
    'ascii_renderer.py',       # Obsolete ASCII View
    'image_view_widget.py',    # Obsolete Terminal Image Logic
    'combine_codebase.py',
    'readme_old.md',
    'list_files.py',
    'requirements.txt',
    'requirements-dev.txt',
    'combine_codebase.py',
    'diagnose_tb.py',
}
# --- End Configuration ---

def is_excluded_dir(dir_name, dir_path, root_dir, exclude_dirs):
    if dir_name.startswith('.') or dir_name in exclude_dirs:
        return True
    rel_path = os.path.relpath(dir_path, root_dir).replace('\\', '/')
    for ex in exclude_dirs:
        if rel_path == ex or rel_path.endswith('/' + ex):
            return True
    return False

def aggregate_files(root_dir, file_groups, exclude_dirs, exclude_files):
    file_paths_by_group = defaultdict(list)
    total_files_found = 0
    all_include_extensions = {ext for group in file_groups.values() for ext in group}

    for dirpath, dirnames, filenames in os.walk(root_dir, topdown=True):
        valid_dirs = []
        for d in dirnames:
            if not is_excluded_dir(d, os.path.join(dirpath, d), root_dir, exclude_dirs):
                valid_dirs.append(d)
        dirnames[:] = valid_dirs

        for filename in filenames:
            if filename in exclude_files or filename.startswith('.'):
                continue
            file_ext = os.path.splitext(filename)[1]
            if file_ext in all_include_extensions:
                file_paths_by_group[file_ext].append(os.path.join(dirpath, filename))

    final_aggregated_content = []
    # Logical order for reading the project
    ext_priority = ['.md', '.toml', '.rs', '.py', '.html', '.yaml', '.json']

    processed_paths = set()

    # Sort groups by priority
    all_paths = []
    for group in file_groups.values():
        for ext in group:
            for path in sorted(file_paths_by_group[ext]):
                if path not in processed_paths:
                    all_paths.append(path)
                    processed_paths.add(path)

    for file_path in all_paths:
        total_files_found += 1
        rel_path = os.path.relpath(file_path, root_dir).replace("\\", "/")

        try:
            with io.open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # ADDED: Filename Header for context
            header = f"\n\n{'='*80}\nFILE: {rel_path}\n{'='*80}\n"
            final_aggregated_content.append(header + content)
        except Exception as e:
            print(f"Skipping {rel_path}: {e}")

    print(f"Aggregated {total_files_found} files.")
    return "".join(final_aggregated_content)

if __name__ == "__main__":
    print(f"Aggregating rldeck codebase...")
    output = aggregate_files(PROJECT_ROOT, FILE_GROUPS, EXCLUDE_DIRS, EXCLUDE_FILES)

    with io.open(os.path.join(PROJECT_ROOT, OUTPUT_FILENAME), 'w', encoding='utf-8') as f:
        f.write(output)
    print(f"Done! Created {OUTPUT_FILENAME}")
