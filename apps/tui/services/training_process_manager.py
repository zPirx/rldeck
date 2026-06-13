# apps/tui/services/training_process_manager.py

import asyncio
import os
import json
import time
import logging
import re
from typing import List, Optional, Dict, Any
from collections import deque

from textual.app import App
from textual.css.query import NoMatches
from pydantic import ValidationError

from ..ui.messages import (
    ProcessExited, MetricUpdate, MetricUpdatePayload, StatusUpdate,
    StatusUpdatePayload, LiveVideoAvailable, RunNameUpdate
)

# Patterns to suppress noisy C++ logs from TensorFlow/CUDA during initialization
TF_NOISE_PATTERNS = (
    "Unable to register cuFFT",
    "InitializeLog()",
    "cuDNN factory",
    "cuBLAS factory",
    "computation placer",
    "Created device",
    "XLA_GPU_Device",
    "Numa nodes"
)

UI_UPDATE_INTERVAL = 0.1

class TrainingProcessManager:
    """
    Manages the lifecycle of the training subprocess.
    Interprets IPC JSON streams for real-time data and stderr for raw logs.
    """
    def __init__(self, app: App):
        self.app = app
        self.training_process: Optional[asyncio.subprocess.Process] = None
        self.temp_config_path: Optional[str] = None
        self.final_run_output_dir: Optional[str] = None
        self.stop_reason: str = "completed"

        self.latest_metrics_snapshot: Optional[Dict[str, Any]] = None
        self.latest_status_snapshot: Optional[Dict[str, Any]] = None

        self._metric_buffer: Optional[MetricUpdatePayload] = None
        self._status_buffer: Optional[StatusUpdatePayload] = None
        self._log_ui_buffer: List[str] =[]
        self._full_log_buffer: List[str] =[]

        self.log_capture: List[str] =[]
        self._termination_history = deque(maxlen=100)
        self._throttler_task: Optional[asyncio.Task] = None
        self._is_active: bool = False
        self._last_steps_per_sec: float = 0.0

    def is_running(self) -> bool:
        return self.training_process is not None and self.training_process.returncode is None

    def get_steps_per_sec(self) -> float:
        if self.latest_metrics_snapshot and self.latest_metrics_snapshot.get("steps_per_sec", 0) > 0:
            return float(self.latest_metrics_snapshot["steps_per_sec"])
        return self._last_steps_per_sec

    def get_termination_ratios(self) -> Dict[str, float]:
        if not self._termination_history:
            return {"wall": 0, "self": 0, "timeout": 0}
        total = len(self._termination_history)
        counts = {
            "wall": self._termination_history.count("wall_collision"),
            "self": self._termination_history.count("self_collision"),
            "timeout": self._termination_history.count("timeout")
        }
        return {k: (v / total) * 100 for k, v in counts.items()}

    def start_training(self, command: List[str], temp_config_path: str):
        if self.is_running():
            self.app.notify("A training process is already running.", severity="warning")
            return

        self.temp_config_path = temp_config_path
        self.stop_reason = "completed"
        self.final_run_output_dir = None
        self._is_active = True

        self.log_capture.clear()
        self._termination_history.clear()
        self._log_ui_buffer.clear()
        self.latest_metrics_snapshot = None
        self.latest_status_snapshot = None
        self._metric_buffer = None
        self._status_buffer = None
        self._last_steps_per_sec = 0.0

        self.app.run_worker(self._run_training_subprocess(command), exclusive=True, group="training_process")
        self._throttler_task = asyncio.create_task(self._ui_update_loop())

    def stop_training(self, reason: str = "interrupted"):
        self.stop_reason = reason
        if self.is_running():
            self.app.send_ipc_command({"command": "request_stop_graceful"})

    async def _ui_update_loop(self):
        try:
            while self._is_active:
                start_time = time.monotonic()
                if self._log_ui_buffer:
                    logs_to_push = self._log_ui_buffer[-50:] # OPTIMIZATION: Cap at 50 lines
                    self._log_ui_buffer.clear()
                    self.app.call_later(self._write_to_condensed_log, logs_to_push)

                # OPTIMIZATION: Batch stderr full logs instead of calling UI for every line
                if hasattr(self, '_full_log_buffer') and self._full_log_buffer:
                    full_logs_to_push = self._full_log_buffer[:]
                    self._full_log_buffer.clear()
                    self.app.call_later(self._batch_write_full_logs, full_logs_to_push)

                if self._metric_buffer:
                    payload = self._metric_buffer
                    self._metric_buffer = None
                    self.app.post_message(MetricUpdate(payload))

                if self._status_buffer:
                    payload = self._status_buffer
                    self._status_buffer = None
                    self.app.post_message(StatusUpdate(payload))

                elapsed = time.monotonic() - start_time
                await asyncio.sleep(max(0.01, UI_UPDATE_INTERVAL - elapsed))
        except asyncio.CancelledError: pass

    def _write_to_condensed_log(self, lines: List[str]):
        try:
            from ..tabs.live_session_tab import LiveSessionTab
            live_tab = self.app.query_one(LiveSessionTab)
            for line in lines: live_tab.add_condensed_log_line(line)
        except NoMatches: pass

    def _batch_write_full_logs(self, lines: List[str]):
        try:
            from ..tabs.logs_tab import LogsTab
            from ..tabs.training_log_tab import TrainingLogTab
            full_log_tab = self.app.query_one("LogsTab").query_one("TrainingLogTab")
            full_log_tab.add_log_line("\n".join(lines))
        except NoMatches:
            # FIX: Check safely and initialize if missing
            if not hasattr(self.app, "_pre_load_training_log"):
                self.app._pre_load_training_log = deque(maxlen=1000)
            self.app._pre_load_training_log.extend(lines)

    async def _run_training_subprocess(self, command: List[str]):
        try:
            self.training_process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env={**os.environ, "PYTHONUNBUFFERED": "1"},
                cwd="."
            )
            await asyncio.gather(
                self._read_ipc_stream(self.training_process.stdout),
                self._read_log_stream(self.training_process.stderr)
            )
            return_code = await self.training_process.wait()
            reason = "error" if return_code != 0 else self.stop_reason
            self.app.post_message(ProcessExited(return_code=return_code, reason=reason, run_output_dir=self.final_run_output_dir))
        except Exception as e:
            logging.error(f"Trainer Subprocess Failed: {e}", exc_info=True)
            self.app.post_message(ProcessExited(return_code=None, reason="error", run_output_dir=None))
        finally:
            self._is_active = False
            if self._throttler_task: self._throttler_task.cancel()
            self.training_process = None
            if self.temp_config_path and os.path.exists(self.temp_config_path):
                try: os.remove(self.temp_config_path)
                except OSError: pass

    async def _read_ipc_stream(self, stream: asyncio.StreamReader):
        buffer = ""
        while True:
            chunk = await stream.read(4096)
            if not chunk: break
            buffer += chunk.decode('utf-8', errors='replace')
            while "::IPC_MESSAGE_END" in buffer:
                start_index = buffer.find("IPC_MESSAGE_START::")
                end_index = buffer.find("::IPC_MESSAGE_END")
                if start_index != -1:
                    json_str = buffer[start_index + 19 : end_index]
                    self._process_ipc_message(json_str)
                buffer = buffer[end_index + 17 :]

    def _process_ipc_message(self, json_str: str):
        try:
            data = json.loads(json_str)
            if not isinstance(data, dict): return
            msg_type = data.get("type")
            payload = data.get("payload", {})

            if msg_type == "metric_update":
                if not payload.get("steps_per_sec"): payload["steps_per_sec"] = self._last_steps_per_sec
                self.latest_metrics_snapshot = payload
                try:
                    p_obj = MetricUpdatePayload(**payload)
                    self._metric_buffer = p_obj
                    if p_obj.termination_reason: self._termination_history.append(p_obj.termination_reason)
                    line = payload.get("formatted_log_line")
                    if line and line != "None":
                        self.log_capture.append(line)
                        self._log_ui_buffer.append(line)
                except ValidationError: pass

            elif msg_type == "status_update":
                if payload.get("run_output_dir"):
                    self.final_run_output_dir = payload["run_output_dir"]
                    self.app.current_run_output_dir = payload["run_output_dir"]

                self.latest_status_snapshot = payload
                try: self._status_buffer = StatusUpdatePayload(**payload)
                except ValidationError: pass

            elif msg_type == "live_video_update":
                self.app.post_message(LiveVideoAvailable(payload["path"]))
            elif msg_type == "run_name_update":
                self.app.post_message(RunNameUpdate(payload["run_name"]))

            # NEW: Catch the high score IPC message and forward it to the App
            elif msg_type == "high_score_achieved":
                from ..ui.messages import HighScoreAchieved
                self.app.post_message(HighScoreAchieved(new_score=payload["score"]))

        except Exception: pass

    async def _read_log_stream(self, stream: asyncio.StreamReader):
        # Regex to catch Python's standard logging timestamp format
        log_pattern = re.compile(r"^\d{4}-\d{2}-\d{2}\s\d{2}:\d{2}:\d{2},\d{3}\s-\sINFO")

        while True:
            line = await stream.readline()
            if not line: break
            line_str = line.decode('utf-8', errors='replace').strip()
            if not line_str: continue

            if line_str.startswith('{"type":') and 'perf_metric' in line_str:
                try:
                    perf_data = json.loads(line_str)
                    self._last_steps_per_sec = float(perf_data.get("steps_per_sec", 0.0))
                    if self.latest_metrics_snapshot: self.latest_metrics_snapshot["steps_per_sec"] = self._last_steps_per_sec
                except: pass
                continue

            if any(p in line_str for p in TF_NOISE_PATTERNS):
                continue
            if "Video saved to" in line_str or "Configured TensorFlow" in line_str:
                continue

            self.log_capture.append(line_str)
            if not hasattr(self, '_full_log_buffer'): self._full_log_buffer =[]
            self._full_log_buffer.append(line_str)
