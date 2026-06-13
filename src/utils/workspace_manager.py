# src/utils/workspace_manager.py

import os
import shutil
import pathlib
import datetime
import zipfile
from typing import List, Callable, Optional

# --- Robust Path Constants ---
_PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[2]

# NOTE: In the new architecture, we don't copy default configs to user space automatically
# unless specifically requested by an "Import/Export" feature.
# But we keep the constants for legacy compatibility or future use.
DEFAULT_CONFIGS_SRC_DIR = _PROJECT_ROOT / "configs" / "definitions"
CONFIGS_DEST_DIR = _PROJECT_ROOT / "configs" / "presets"
OUTPUT_DIR = _PROJECT_ROOT / "output"

# --- Active Configuration Constants ---
TEMP_FILES_TARGETS = [".pytest_cache/", "__pycache__/", ".hypothesis/", "htmlcov/", ".coverage", "data/temp/"]

def ensure_default_configs_exist():
    """
    Deprecated in Phase 2: Config Manager handles definitions vs presets.
    Kept empty to avoid breaking calls from TUI init.
    """
    pass

def log_and_run(log_callback: Callable[[str], None], function: Callable, *args, **kwargs):
    """Wrapper to log the start/end of an operation and run it."""
    try: function(log_callback=log_callback, *args, **kwargs)
    except Exception as e: log_callback(f"[bold red]  - ERROR: {e}[/bold red]")

def create_backup(backup_name_desc: str, items_to_backup: List[str], log_callback: Callable[[str], None]) -> bool:
    """Creates a ZIP archive of specified files and directories."""
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f"backup_{backup_name_desc}_{timestamp}.zip"
    log_callback(f"Creating backup: {backup_filename}...")
    try:
        with zipfile.ZipFile(backup_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for item_path_str in items_to_backup:
                item_path = pathlib.Path(item_path_str)
                if not item_path.exists(): log_callback(f"  Skipping non-existent: {item_path_str}"); continue
                if item_path.is_file(): zipf.write(item_path, item_path.name); log_callback(f"  + Backed up file: {item_path_str}")
                elif item_path.is_dir():
                    for root, _, files in os.walk(item_path):
                        for file in files:
                            full_path = pathlib.Path(root) / file; archive_name = full_path.relative_to(item_path.parent); zipf.write(full_path, archive_name)
                    log_callback(f"  + Backed up directory: {item_path_str}")
        log_callback("\n[bold green]Backup created successfully.[/bold green]"); return True
    except Exception as e:
        log_callback(f"\n[bold red]ERROR: FAILED TO CREATE BACKUP: {e}[/bold red]"); return False

def delete_item(item_path_str: str, log_callback: Callable[[str], None]):
    """Deletes a file or directory robustly."""
    item_path = pathlib.Path(item_path_str)
    if not item_path.exists(): return
    try:
        if item_path.is_file(): item_path.unlink()
        elif item_path.is_dir(): shutil.rmtree(item_path)
        log_callback(f"  - Deleted: {item_path_str}")
    except Exception as e: log_callback(f"  [bold red]- ERROR deleting {item_path_str}: {e}[/bold red]")

def clean_interim_artifacts(game_name: str, log_callback: Callable[[str], None]):
    """Cleans intermediate training outputs like checkpoints and interval videos."""
    if not OUTPUT_DIR.is_dir():
        log_callback(f"No '{OUTPUT_DIR}' directory found to clean."); return
    log_callback(f"\nCleaning interim artifacts from '{OUTPUT_DIR}'...")
    deleted_items_count = 0
    for run_config_file in OUTPUT_DIR.rglob("run_config_resolved.json"):
        run_dir = run_config_file.parent
        log_callback(f"  Cleaning run: {run_dir.name}")
        chkpt_dir = run_dir / "checkpoints"
        if chkpt_dir.is_dir():
            for chkpt in chkpt_dir.iterdir():
                if chkpt.is_dir() and not chkpt.name.endswith("_final"):
                    delete_item(str(chkpt), log_callback); deleted_items_count += 1
        interval_video_path = run_dir / "video" / "interval_videos"
        if interval_video_path.exists():
            delete_item(str(interval_video_path), log_callback); deleted_items_count += 1
        for f in run_dir.glob("summary_interim*.json"):
            delete_item(str(f), log_callback); deleted_items_count += 1
    if deleted_items_count > 0:
        log_callback(f"\n[bold green]Interim artifact cleanup complete. Removed {deleted_items_count} items.[/bold green]")
    else:
        log_callback("\n[bold]No interim artifacts found to clean.[/bold]")

def clean_project_temp_files(log_callback: Callable[[str], None]):
    """Deletes temporary Python and development files from the project root."""
    log_callback("\nCleaning temporary project files...")
    for item in TEMP_FILES_TARGETS: delete_item(str(_PROJECT_ROOT / item), log_callback)
    log_callback("\n[bold green]Temp file cleanup complete.[/bold green]")
