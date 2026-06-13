import os
import json
import pathlib
import sys
import shutil
import subprocess
import logging
from typing import Dict, Any, Optional, List

from textual.app import App
from textual.worker import get_current_worker
from textual.css.query import NoMatches

from src.utils import workspace_manager
from ..ui.messages import LogWorkspace, RunsDataChanged, ConfigChanged, SetupFinetuneUI, WorkspaceActionCompleted
from ..widgets.plot_controls import PlotControls

logger = logging.getLogger(__name__)

class WorkspaceService:
    def __init__(self, app: App):
        self.app = app
        self.ui_settings: Dict[str, Any] = {}
        self.ui_settings_path = "data/user_config/ui_config.json"
        os.makedirs(os.path.dirname(self.ui_settings_path), exist_ok=True)

    def get_live_ui_settings(self) -> Dict[str, Any]:
        live_settings = self.ui_settings.copy()
        try:
            from ..tabs.settings_tab import SettingsTab
            settings_tab = self.app.query_one(SettingsTab)
            live_settings.update(settings_tab.get_settings())
        except NoMatches: pass
        try:
            plot_ctrls = self.app.query_one(PlotControls)
            live_settings['plot_visibility'] = plot_ctrls.get_visibility()
        except NoMatches: pass
        try:
            sidebar = self.app.query_one("#right_sidebar")
            live_settings['sidebar_hidden'] = sidebar.has_class("-hidden")
        except NoMatches: pass
        try:
            from ..tabs.configuration_tab import ConfigurationTab
            config_tab = self.app.query_one(ConfigurationTab)
            live_settings['expanded_config_paths'] = list(config_tab.get_expanded_node_paths())
        except NoMatches: pass
        if self.app.game_name:
            live_settings['last_game_name'] = self.app.game_name

        vm = self.app.view_model
        preset_to_save = vm.selected_preset or vm.base_preset_name
        if preset_to_save and not any(x in preset_to_save for x in["continuation_of", "loaded_from"]):
            live_settings['last_selected_preset'] = preset_to_save

        return live_settings

    def load_ui_settings(self):
        try:
            if os.path.exists(self.ui_settings_path):
                with open(self.ui_settings_path, 'r', encoding='utf-8') as f:
                    self.ui_settings = json.load(f)
        except (json.JSONDecodeError, IOError):
            self.ui_settings = {}

    def save_ui_settings(self):
        try:
            current_state = self.get_live_ui_settings()
            with open(self.ui_settings_path, 'w', encoding='utf-8') as f:
                json.dump(current_state, f, indent=2)
            self.ui_settings = current_state
        except Exception as e:
            logger.error(f"Failed to save UI settings: {e}")

    def execute_action(self, action_id: str, params: Optional[Dict[str, Any]] = None):
        if not self.app.game_name:
            self.app.notify("Action failed: No active game loaded.", severity="error")
            return

        self.app.workspace_busy = True
        self.app.run_worker(
            self._run_workspace_action_worker(action_id, self.app.game_name, params),
            exclusive=True,
            group="workspace_actions"
        )

    async def _run_workspace_action_worker(self, action_id: str, game_name: str, params: Optional[Dict[str, Any]]):
        worker = get_current_worker()

        def log_to_ui(line: str):
            if not worker.is_cancelled:
                self.app.post_message(LogWorkspace(line))

        try:
            if action_id == 'sync_runs':
                log_to_ui("Syncing Preset files...")
                self.app.view_model.metadata_manager.rescan_presets()
                log_to_ui("Syncing Run Output folders...")
                self.app.view_model.metadata_manager.rescan_runs()
                self.app.post_message(RunsDataChanged())
                log_to_ui("[bold green]Sync Complete.[/]")

            elif action_id == 'setup_finetune_session' and params:
                run_path = params.get("path")
                run_id = params.get("run_id")
                if run_path and run_id:
                    chkpt_base = os.path.join(run_path, "checkpoints")
                    all_chkpts =[os.path.join(chkpt_base, d) for d in os.listdir(chkpt_base) if os.path.isdir(os.path.join(chkpt_base, d))]
                    if all_chkpts:
                        latest_path = max(all_chkpts, key=os.path.getmtime)
                        success, err = self.app.view_model.prepare_run_for_continuation(latest_path, run_id)
                        if success:
                            self.app.post_message(SetupFinetuneUI(base_run_id=run_id))
                        else:
                            log_to_ui(f"[red]Setup Error: {err}[/]")

            elif action_id == 'delete_runs' and params:
                run_ids = params.get("run_ids",[])
                delete_disk = params.get("delete_from_disk", True)

                deleted_count = 0
                for run_id in run_ids:
                    details = self.app.view_model.metadata_manager.get_run_details(run_id)
                    if details:
                        if delete_disk and details.get("output_path"):
                            shutil.rmtree(details["output_path"], ignore_errors=True)
                        self.app.view_model.metadata_manager.delete_training_run(run_id)
                        log_to_ui(f"Deleted run: {run_id}")
                        deleted_count += 1

                log_to_ui(f"[bold green]Successfully deleted {deleted_count} run(s).[/bold green]")
                self.app.post_message(RunsDataChanged())

            elif action_id == 'clean_orphans':
                db = self.app.view_model.metadata_manager
                log_to_ui("Scanning for orphaned folders...")
                cursor = db.get_connection().cursor()
                cursor.execute("SELECT output_path FROM training_runs")
                db_paths = {pathlib.Path(row['output_path']).resolve() for row in cursor.fetchall()}
                conn = cursor.connection
                conn.close()

                output_dir = pathlib.Path("output")
                deleted_orphans = 0

                if output_dir.exists():
                    for game_dir in output_dir.iterdir():
                        if not game_dir.is_dir(): continue
                        for agent_type_dir in game_dir.iterdir():
                            if not agent_type_dir.is_dir(): continue
                            for run_dir in agent_type_dir.iterdir():
                                if not run_dir.is_dir(): continue
                                if run_dir.resolve() not in db_paths:
                                    try:
                                        shutil.rmtree(run_dir)
                                        deleted_orphans += 1
                                        log_to_ui(f"Deleted orphaned folder: {run_dir.name}")
                                    except Exception as e:
                                        log_to_ui(f"[red]Failed to delete {run_dir.name}: {e}[/]")

                log_to_ui(f"[bold green]Cleanup complete. Removed {deleted_orphans} orphaned folders.[/bold green]")
                self.app.post_message(RunsDataChanged())

            elif action_id == 'load_config_from_run' and params:
                path = params.get("path")
                if path:
                    cfg_file = os.path.join(path, "run_config_resolved.json")
                    if os.path.exists(cfg_file):
                        success, err = self.app.view_model.load_config_from_path(cfg_file)
                        if success:
                            self.app.notify("Config loaded from run output.")
                            self.app.post_message(ConfigChanged(is_full_refresh=True))
                        else:
                            log_to_ui(f"[red]Load Error: {err}[/]")

            elif action_id == 'open_run_folder' and params:
                target_path = params.get("path")
                if target_path and os.path.isdir(target_path):
                    if sys.platform == "win32":
                        os.startfile(target_path)
                    elif sys.platform == "darwin":
                        subprocess.Popen(["open", target_path])
                    else:
                        subprocess.Popen(["xdg-open", target_path])
                    log_to_ui(f"Opened: {target_path}")

        except Exception as e:
            log_to_ui(f"[bold red]Action Error ({action_id}): {e}[/]")
        finally:
            self.app.post_message(WorkspaceActionCompleted())

    def add_quick_param_path(self, path: str):
        custom_paths = self.ui_settings.setdefault("quick_param_paths",[])
        if path not in custom_paths:
            custom_paths.append(path)
            self.save_ui_settings()

    def remove_quick_param_path(self, path: str):
        custom_paths = self.ui_settings.get("quick_param_paths",[])
        if path in custom_paths:
            custom_paths.remove(path)
            self.save_ui_settings()

    def load_high_score(self, game_name: str) -> float:
        try:
            path = "data/user_config/high_scores.json"
            if os.path.exists(path):
                with open(path, "r", encoding='utf-8') as f:
                    return float(json.load(f).get(game_name, 0.0))
        except: pass
        return 0.0

    def save_high_score(self, game_name: str, score: float):
        try:
            path = "data/user_config/high_scores.json"
            os.makedirs(os.path.dirname(path), exist_ok=True)
            scores = {}
            if os.path.exists(path):
                with open(path, "r", encoding='utf-8') as f:
                    scores = json.load(f)
            scores[game_name] = score
            with open(path, "w", encoding='utf-8') as f:
                json.dump(scores, f, indent=2)
        except: pass

    def scan_for_trained_agents(self) -> List[Dict[str, Any]]:
        output_dir = pathlib.Path("output")
        found_agents =[]
        if not output_dir.is_dir(): return[]
        run_dirs = {p.parent.parent for p in output_dir.glob("*/*/*/checkpoints/*")}

        for rd in run_dirs:
            try:
                cfg_p = rd / "run_config_resolved.json"
                if not cfg_p.exists(): continue
                with cfg_p.open('r') as f: config = json.load(f)
                grid = config.get("game_setup", {}).get("grid_size", "N/A")
                algo = config.get("agent", {}).get("algorithm", "N/A")

                summ_p = rd / "summary_final.json"
                max_s, avg_s = 0.0, 0.0
                if summ_p.exists():
                    with summ_p.open('r') as f:
                        res = json.load(f).get("results_summary", {})
                        max_s, avg_s = res.get("overall_max_score", 0.0), res.get("overall_avg_score", 0.0)

                cdb = rd / "checkpoints"
                for chk in cdb.iterdir():
                    if chk.is_dir():
                        found_agents.append({
                            "run_id": rd.name, "short_id": rd.name.split('_')[-1],
                            "grid": grid, "algo": algo, "checkpoint_name": chk.name,
                            "max_score": max_s, "avg_score": avg_s,
                            "path": str(chk.resolve()), "timestamp": chk.stat().st_mtime
                        })
            except: continue
        return sorted(found_agents, key=lambda x: x["timestamp"], reverse=True)
