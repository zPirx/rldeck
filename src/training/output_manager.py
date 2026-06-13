import os
import json
import numpy as np
import collections
import datetime
import math
import traceback
import sys
import re
import logging
from typing import Any, Dict, List, Optional, Union, Tuple

from src.utils.video_utils import save_video
from src.utils.general_utils import robust_json_encoder
from .trainer_configs import TrainerConfig
from src.utils.metadata_manager import MetadataManager

logger = logging.getLogger(__name__)

class TrainingOutputManager:
    def __init__(
        self,
        output_dir_for_run: str,
        run_folder_basename: str,
        run_config_full: Dict[str, Any],
        trainer_config: TrainerConfig,
        is_marl_run: bool,
    ):
        self.output_dir = output_dir_for_run
        self.run_folder_basename = run_folder_basename
        self.run_config_full = run_config_full
        self.trainer_config = trainer_config
        self.is_marl = is_marl_run

        output_settings = self.run_config_full.get("output_settings_config", {})
        self.save_final = output_settings.get("save_final_outputs", True)
        self.save_interim = output_settings.get("save_interim_outputs", False)
        video_params = output_settings.get("video_saving_params", {})
        self.fps = video_params.get("fps", 15)
        self.video_snapshot_interval = video_params.get("snapshot_interval_episodes", 500)

        self.output_resolution_str = video_params.get("live_view_resolution", "320x320")

        os.makedirs(os.path.join(self.output_dir, "video", "interval_videos"), exist_ok=True)
        os.makedirs(os.path.join(self.output_dir, "video", "overall_highlights"), exist_ok=True)
        self.metadata_manager = MetadataManager()

        self.live_video_temp_dir = os.path.abspath("data/temp")
        os.makedirs(self.live_video_temp_dir, exist_ok=True)

    @property
    def raw_metrics_path(self) -> str:
        """Path to per-episode metrics_raw.jsonl (append-only, one row per episode)."""
        return os.path.join(self.output_dir, "metrics_raw.jsonl")

    def generate_and_save_summary(self, is_interim: bool, metrics_manager: Any, trainer_data: Dict, components: Dict, force: bool = False):
        if is_interim and not self.save_interim and not force:
            return

        interval = self.trainer_config.summary_log_interval_episodes
        sampled_data = metrics_manager.get_all_interval_summaries(interval)

        summary = {
            "run_info": self._get_run_info(is_interim, trainer_data),
            "configuration_used": self._get_config_info(components),
            "results_summary": self._get_results_summary(metrics_manager),
            "interval_summaries": sampled_data
        }

        # Always overwrite a single interim summary file
        summary_fn = "summary_interim.json" if is_interim else "summary_final.json"

        try:
            with open(os.path.join(self.output_dir, summary_fn), 'w', encoding='utf-8') as f:
                json.dump(summary, f, indent=2, default=robust_json_encoder)

            logger.info(f"{'Interim' if is_interim else 'Final'} summary saved: {summary_fn}")

            if not is_interim:
                self._log_run_to_database(summary)
        except Exception as e:
            logger.error(f"Failed to save summary JSON: {e}", exc_info=True)

    def _get_results_summary(self, metrics_manager: Any) -> Dict:
        all_eps = metrics_manager.get_all_episode_data_for_summary()
        if not all_eps: return {}
        all_scores =[ep.get("score_agent0") if ep.get("score_agent0") is not None else ep.get("score", 0.0) for ep in all_eps]
        all_steps =[ep.get("steps", 0) for ep in all_eps]
        return {
            "episodes_logged": len(all_eps),
            "termination_counts": dict(metrics_manager.get_termination_reason_counts()),
            "total_env_steps": sum(all_steps),
            "overall_max_score": int(np.max(all_scores)) if all_scores else 0,
            "overall_avg_score": round(float(np.mean(all_scores)), 2) if all_scores else 0,
            "overall_max_steps": int(np.max(all_steps)) if all_steps else 0
        }

    def _log_run_to_database(self, summary: Dict[str, Any]):
        run_info = summary.get("run_info", {}); results = summary.get("results_summary", {})
        config_used = summary.get("configuration_used", {}); full_config = config_used.get("full_run_config", {})
        preset_name = full_config.get("_base_preset_name_for_logging", "ad_hoc_run")
        parent_run_id_match = re.search(r"from_(.+)$", preset_name)
        parent_run_id = parent_run_id_match.group(1) if parent_run_id_match else None

        db_summary = { "run_id": run_info.get("run_name_folder"), "output_path": self.output_dir, "preset_name": preset_name, "timestamp_start": run_info.get("timestamp_start_abs"), "timestamp_end": run_info.get("timestamp_end_abs"), "max_score": results.get("overall_max_score"), "avg_score_final": results.get("overall_avg_score"), "termination_reason": run_info.get("final_termination_reason_code"), "total_env_steps": results.get("total_env_steps"), "termination_counts_json": json.dumps(results.get("termination_counts", {})), "parent_run_id": parent_run_id }

        # >>> conflict_persist_v1
        try:
            from src.utils.conflict_evaluator import evaluate_conflicts
            conflicts = evaluate_conflicts(full_config)
            db_summary["conflicts_json"] = json.dumps(conflicts)
        except Exception as _cerr:
            logger.warning("Could not evaluate conflicts for DB record: %s", _cerr)
            db_summary["conflicts_json"] = "[]"
        # <<< conflict_persist_v1

        try:
            self.metadata_manager.log_training_run(db_summary)
            logger.info("Run results logged to metadata database.")
        except Exception as e:
            logger.warning(f"Failed to log run to metadata database: {e}", exc_info=True)

    def _get_run_info(self, is_interim: bool, trainer_data: Dict) -> Dict:
        info = {"run_name_folder": self.run_folder_basename, "is_interim_summary": is_interim, **trainer_data}
        if not is_interim: info["final_termination_reason_code"] = trainer_data.get("final_termination_code")
        return info

    def _get_config_info(self, components: Dict) -> Dict:
        return { "full_run_config": self.run_config_full, "environment_config": components["env"].get_hyperparameters(), "agents_configs": [agent.get_hyperparameters() for agent in components["agents"]], "feature_extractors_configs": [fe.get_config_dict() for fe in components["fe"]] }

    def should_render_episode_for_video(self, ep_num: int, total_eps: int) -> bool:
        if self.save_final: return True
        if self.save_interim and self.video_snapshot_interval > 0 and ep_num > 0 and ep_num % self.video_snapshot_interval == 0: return True
        return False

    def save_interval_video_if_due(self, episode_summary: Dict[str, Any]):
        if not self.save_interim or self.video_snapshot_interval <= 0: return
        ep_num = episode_summary["episode_num_trainer"]; frames = episode_summary.get("frames",[])
        if not frames or ep_num == 0 or ep_num % self.video_snapshot_interval != 0: return
        res_t = self._get_resolution_tuple()
        vid_dir = os.path.join(self.output_dir, "video", "interval_videos")
        score = episode_summary.get("score_agent0", episode_summary.get("score", 0.0))
        score_str = f"s{int(score)}" if score is not None else "s_na"
        self._save_video_and_log(frames, os.path.join(vid_dir, f"snap_ep{ep_num}_{score_str}.mp4"), self.fps, res_t)

    def save_best_of_video(self, episode_summary: Dict[str, Any], category: str):
        if not self.save_final: return
        frames = episode_summary.get("frames",[])
        if not frames: return
        ep_num = episode_summary["episode_num_trainer"]; steps = episode_summary["steps"]
        score = episode_summary.get("score_agent0", episode_summary.get("score", 0.0))
        score_str = f"s{int(score)}" if score is not None else "s_na"
        res_t = self._get_resolution_tuple()
        overall_dir = os.path.join(self.output_dir, "video", "overall_highlights")
        filename = f"BEST_{category}_ep{ep_num}_sc{score_str}_st{steps}.mp4"
        self._save_video_and_log(frames, os.path.join(overall_dir, filename), self.fps, res_t)

    def save_live_highscore_video(self, episode_summary: Dict[str, Any]) -> Optional[str]:
        frames = episode_summary.get("frames",[])
        if not frames: return None
        res_t = self._get_resolution_tuple()
        try:
            ep_num = episode_summary["episode_num_trainer"]
            score = episode_summary.get("score_agent0", episode_summary.get("score", 0.0))
            score_str = f"s{int(score)}" if score is not None else "s_na"

            # Save directly to the permanent highlights folder so the UI can find it!
            overall_dir = os.path.join(self.output_dir, "video", "overall_highlights")
            os.makedirs(overall_dir, exist_ok=True)
            filename = f"HIGHSCORE_ep{ep_num}_{score_str}.mp4"
            filepath = os.path.join(overall_dir, filename)

            self._save_video_and_log(frames, filepath, self.fps, res_t)
            return filepath
        except Exception as e:
            logger.error(f"Failed to save live high score video: {e}", exc_info=True)
            return None

    def _get_resolution_tuple(self) -> Optional[Tuple[int, int]]:
        res_str = self.output_resolution_str
        if res_str and res_str.lower() not in ['original', 'auto'] and 'x' in res_str.lower():
            try:
                w, h = map(int, res_str.split('x'))
                return w, h
            except ValueError: return None
        return None

    def _save_video_and_log(self, frames: List[np.ndarray], filepath: str, fps: int, res_t: Optional[Tuple[int, int]]):
        save_video(frames, filepath, fps, res_t); logger.info(f"Video saved to {os.path.basename(filepath)}")
