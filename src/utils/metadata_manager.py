# src/utils/metadata_manager.py
import sqlite3
import os
import pathlib
import yaml
import json
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

# Adjusted root calculation for src/utils/metadata_manager.py
_PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[2]

# New Path Constants
DATA_DIR = _PROJECT_ROOT / "data"
DB_DIR = DATA_DIR / "db"
OUTPUT_DIR = _PROJECT_ROOT / "output"
DEFINITIONS_DIR = _PROJECT_ROOT / "presets"  # unified: replaces configs/definitions/
PRESETS_DIR = _PROJECT_ROOT / "presets"  # unified: replaces configs/presets/

class MetadataManager:
    def __init__(self):
        self.db_path = DB_DIR / "metadata.db"
        # Ensure DB directory exists (critical fix)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_db()
        self.rescan_presets()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize_db(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS presets (name TEXT PRIMARY KEY, filepath TEXT NOT NULL, game TEXT, description TEXT, tags TEXT, is_default INTEGER DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, modified TEXT)
        """)
        # Migration: add modified column if it doesn't exist yet
        try:
            cursor.execute("ALTER TABLE presets ADD COLUMN modified TEXT")
        except Exception:
            pass
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS training_runs (run_id TEXT PRIMARY KEY, output_path TEXT NOT NULL, preset_name TEXT, timestamp_start REAL, timestamp_end REAL, max_score REAL, avg_score_final REAL, termination_reason TEXT, date_completed TEXT, total_env_steps INTEGER, termination_counts_json TEXT, parent_run_id TEXT, conflicts_json TEXT)
        """)
        # Migration: a store created before conflicts_json joined the table gains the column log_training_run writes.
        try:
            cursor.execute("ALTER TABLE training_runs ADD COLUMN conflicts_json TEXT")
        except sqlite3.OperationalError:
            pass
        conn.commit()
        conn.close()

    def rescan_presets(self):
        conn = self.get_connection(); cursor = conn.cursor()

        # Scan both Definitions (True default) and Presets (False default)
        preset_dirs = { str(DEFINITIONS_DIR): True, str(PRESETS_DIR): False }

        disk_presets = {}
        for dir_path_str, is_default in preset_dirs.items():
            dir_path = pathlib.Path(dir_path_str)
            if not dir_path.is_dir(): continue
            for yaml_file in dir_path.rglob("*.yaml"):
                if yaml_file.name.startswith("temp_"): continue
                rel_path = yaml_file.relative_to(dir_path)
                preset_name = str(rel_path.with_suffix("")).replace(os.sep, "/")
                disk_presets[preset_name] = (str(yaml_file.resolve()), is_default)

        cursor.execute("SELECT name, filepath FROM presets WHERE name != 'ad_hoc_run'")
        db_presets = {row['name']: row['filepath'] for row in cursor.fetchall()}

        for name, (path, is_default) in disk_presets.items():
            try:
                with open(path, 'r', encoding='utf-8') as f: content = yaml.safe_load(f) or {}
                metadata = content.get("metadata", {}); description = metadata.get("user_description", "No description.")
                game = metadata.get("game_name", "unknown"); tags = metadata.get("tags", [])
                tags_json = json.dumps(tags) if isinstance(tags, list) else "[]"
                mtime_str = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M:%S")
                cursor.execute(
                    """INSERT OR REPLACE INTO presets (name, filepath, game, description, tags, is_default, created_at, modified) VALUES (?, ?, ?, ?, ?, ?, COALESCE((SELECT created_at FROM presets WHERE name=?), CURRENT_TIMESTAMP), ?)""",
                    (name, path, game, description, tags_json, int(is_default), name, mtime_str)
                )
            except Exception as e: print(f"[MetadataManager] Warning: Could not parse {path}: {e}")

        presets_to_delete = set(db_presets.keys()) - set(disk_presets.keys())
        if presets_to_delete: cursor.executemany("DELETE FROM presets WHERE name = ?", [(name,) for name in presets_to_delete])
        conn.commit(); conn.close()

    def rescan_runs(self) -> Tuple[int, int]:
        if not OUTPUT_DIR.is_dir(): return 0, 0
        conn = self.get_connection(); cursor = conn.cursor()
        disk_run_paths_with_summary = {p.parent for p in OUTPUT_DIR.glob("*/*/*/summary_final.json")}
        for run_path in disk_run_paths_with_summary:
            run_id = run_path.name
            summary_path = run_path / "summary_final.json"
            try:
                with summary_path.open('r') as f: summary = json.load(f)
                run_info = summary.get("run_info", {}); results = summary.get("results_summary", {})
                config = summary.get("configuration_used", {}).get("full_run_config", {})
                db_summary = {
                    "run_id": run_id, "output_path": str(run_path.resolve()),
                    "preset_name": config.get("_base_preset_name_for_logging", "ad_hoc_run"),
                    "timestamp_start": run_info.get("timestamp_start_abs"),
                    "timestamp_end": run_info.get("timestamp_end_abs"),
                    "max_score": results.get("overall_max_score"),
                    "avg_score_final": results.get("overall_avg_score"),
                    "termination_reason": run_info.get("final_termination_code"),
                    "total_env_steps": results.get("total_env_steps"),
                    "termination_counts_json": json.dumps(results.get("termination_counts", {})),
                    "parent_run_id": config.get("metadata", {}).get("run_name_prefix")
                }
                self.log_training_run(db_summary, cursor=cursor)
            except (IOError, json.JSONDecodeError): continue
        conn.commit()
        all_disk_run_paths = {p.parent for p in OUTPUT_DIR.glob("*/*/*/run_config_resolved.json")}
        disk_run_ids = {p.name for p in all_disk_run_paths}
        cursor.execute("SELECT run_id FROM training_runs")
        db_run_ids = {row['run_id'] for row in cursor.fetchall()}
        runs_to_delete = db_run_ids - disk_run_ids
        if runs_to_delete: cursor.executemany("DELETE FROM training_runs WHERE run_id = ?", [(run_id,) for run_id in runs_to_delete]); conn.commit()
        conn.close()
        return len(disk_run_ids), len(runs_to_delete)

    def find_presets(self, query: str, game: Optional[str] = None, sort_by: str = "created_at", sort_order: str = "DESC") -> List[Dict[str, Any]]:
        conn = self.get_connection(); valid_sort_columns = ["name", "game", "created_at", "is_default"]
        safe_sort_by = sort_by if sort_by in valid_sort_columns else "created_at"
        safe_sort_order = "DESC" if sort_order.upper() == "DESC" else "ASC"
        sql_query = "SELECT * FROM presets WHERE (name LIKE ? OR description LIKE ? OR tags LIKE ?)"
        params = [f"%{query}%"] * 3
        if game: sql_query += " AND game = ?"; params.append(game)
        sql_query += f" ORDER BY is_default DESC, {safe_sort_by} {safe_sort_order}"
        cursor = conn.execute(sql_query, params); results = [dict(row) for row in cursor.fetchall()]
        conn.close(); return results

    def get_preset_details(self, key: Any, table: str = "presets", key_col: str = "name") -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        cursor = conn.execute(f"SELECT * FROM {table} WHERE {key_col} = ?", (str(key),))
        result = cursor.fetchone(); conn.close()
        return dict(result) if result else None

    def delete_preset(self, preset_name: str) -> Tuple[bool, str]:
        details = self.get_preset_details(preset_name)
        if not details: return False, "Preset not found in database."
        if details.get('is_default'): return False, "Default presets cannot be deleted."
        filepath_to_delete = details['filepath']; conn = self.get_connection(); cursor = conn.cursor()
        cursor.execute("DELETE FROM presets WHERE name = ?", (preset_name,)); conn.commit()
        if cursor.rowcount > 0:
            try:
                if os.path.exists(filepath_to_delete): os.remove(filepath_to_delete)
                conn.close(); return True, ""
            except OSError as e: conn.close(); return False, f"Failed to delete file: {e}"
        else: conn.close(); return False, "Preset not in database."

    def update_preset_metadata(self, old_name: str, new_name: str, new_filepath: str, new_tags: List[str], is_default: bool):
        conn = self.get_connection(); cursor = conn.cursor()
        cursor.execute("UPDATE presets SET name = ?, filepath = ?, tags = ?, is_default = ? WHERE name = ?", (new_name, new_filepath, json.dumps(new_tags), int(is_default), old_name))
        conn.commit(); conn.close()

    def log_training_run(self, run_summary: Dict[str, Any], cursor: Optional[sqlite3.Cursor] = None):
        manage_connection = cursor is None
        if manage_connection: conn = self.get_connection(); db_cursor = conn.cursor()
        else: db_cursor = cursor
        # >>> conflict_persist_mm_v1
        sql = """INSERT OR REPLACE INTO training_runs (run_id, output_path, preset_name, timestamp_start, timestamp_end, max_score, avg_score_final, termination_reason, date_completed, total_env_steps, termination_counts_json, parent_run_id, conflicts_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
        ts_end = run_summary.get("timestamp_end")
        date_completed = datetime.fromtimestamp(ts_end).strftime('%Y-%m-%d') if ts_end else None
        params = (
            run_summary.get("run_id"), run_summary.get("output_path"), run_summary.get("preset_name"),
            run_summary.get("timestamp_start"), ts_end, run_summary.get("max_score"),
            run_summary.get("avg_score_final"), run_summary.get("termination_reason"),
            date_completed, run_summary.get("total_env_steps"),
            run_summary.get("termination_counts_json"), run_summary.get("parent_run_id"),
            run_summary.get("conflicts_json"),
        )
        # <<< conflict_persist_mm_v1
        db_cursor.execute(sql, params)
        if manage_connection: conn.commit(); conn.close()

    def find_training_runs(self, run_id_query: str = "", max_score_less_than: Optional[float] = None, preset_name: Optional[str] = None, min_score: Optional[float] = None, sort_by: str = "timestamp_end", sort_order: str = "DESC") -> List[Dict[str, Any]]:
        conn = self.get_connection(); conditions = []; params = []
        if run_id_query: conditions.append("(run_id LIKE ? OR preset_name LIKE ? OR parent_run_id LIKE ?)"); params.extend([f"%{run_id_query}%"] * 3)
        if preset_name: conditions.append("preset_name LIKE ?"); params.append(f"%{preset_name}%")
        if max_score_less_than is not None: conditions.append("max_score < ?"); params.append(max_score_less_than)
        if min_score is not None: conditions.append("max_score >= ?"); params.append(min_score)
        sql = "SELECT * FROM training_runs"
        if conditions: sql += " WHERE " + " AND ".join(conditions)
        valid_sort_columns = ["run_id", "preset_name", "max_score", "timestamp_end"]
        sort_by_safe = sort_by if sort_by in valid_sort_columns else "timestamp_end"
        sort_order_safe = "DESC" if sort_order.upper() == "DESC" else "ASC"
        sql += f" ORDER BY {sort_by_safe} {sort_order_safe}"
        cursor = conn.execute(sql, params); results = [dict(row) for row in cursor.fetchall()]
        conn.close(); return results

    def get_run_details(self, run_id: str) -> Optional[Dict[str, Any]]:
        return self.get_preset_details(run_id, table="training_runs", key_col="run_id")

    def delete_training_run(self, run_id: str):
        conn = self.get_connection(); cursor = conn.cursor()
        cursor.execute("DELETE FROM training_runs WHERE run_id = ?", (run_id,))
        conn.commit(); conn.close()
