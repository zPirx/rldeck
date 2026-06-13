# apps/tui/ui/messages.py
from pydantic import BaseModel, Field
from typing import Optional, Union, Dict, Any, Literal, List
import numpy as np
from textual.message import Message

class LogMessage(Message):
    """A message to carry log records to the main app."""
    def __init__(self, log_line: str):
        super().__init__()
        self.log_line = log_line

class BaseMessagePayload(BaseModel): model_config = {"extra": "forbid"}

class MetricUpdatePayload(BaseMessagePayload):
    # Core tracking
    episode_current: int
    episode_total: int
    steps_current: int

    # Metrics
    avg_score_100: Optional[float] = None
    max_score_run: Optional[float] = None
    eta_str: Optional[str] = "Calculating..."
    formatted_log_line: Optional[str] = ""
    termination_reason: Optional[str] = "running"
    score_delta: Optional[float] = 0.0
    steps_per_sec: Optional[float] = 0.0
    sample_efficiency: Optional[float] = 0.0

    # Curriculum
    curriculum_stage: Optional[int] = None
    curriculum_start_length: Optional[int] = None

    # Agent specific
    score: Optional[float] = None
    score0: Optional[float] = None
    score1: Optional[float] = None
    avg_loss_100: Optional[float] = None
    epsilon: Optional[Union[str, float]] = None
    winner: Optional[Union[int, str]] = None
    avg_steps_100: Optional[float] = None
    max_steps_run: Optional[int] = None

class StatusUpdatePayload(BaseMessagePayload):
    status: Literal["starting", "warmup", "warmup_complete", "running", "finished", "error", "directory_ready"]
    message: str
    progress: Optional[int] = None
    total: Optional[int] = None
    run_output_dir: Optional[str] = None

class StructuredLogMessage(BaseModel):
    type: Literal["metric_update", "status_update", "run_end", "live_video_update", "run_name_update"]
    payload: Union[MetricUpdatePayload, StatusUpdatePayload, Dict[str, Any]]

class MetricUpdate(Message):
    def __init__(self, payload: MetricUpdatePayload) -> None: super().__init__(); self.payload = payload
class StatusUpdate(Message):
    def __init__(self, payload: StatusUpdatePayload) -> None: super().__init__(); self.payload = payload
class RunNameUpdate(Message):
    def __init__(self, run_name: str) -> None: super().__init__(); self.run_name = run_name
class LogWorkspace(Message):
    def __init__(self, line: str) -> None: super().__init__(); self.line = line

class RunStarted(Message):
    def __init__(self, run_id: str, preset_name: str, start_time: float):
        super().__init__()
        self.run_id = run_id
        self.preset_name = preset_name
        self.start_time = start_time

class ProcessExited(Message):
    def __init__(self, return_code: Optional[int], reason: Literal["completed", "interrupted", "error"], run_output_dir: Optional[str]) -> None:
        super().__init__()
        self.return_code = return_code
        self.reason = reason
        self.run_output_dir = run_output_dir
        self.error = reason == "error"

class ConfigChanged(Message):
    def __init__(self, is_full_refresh: bool = False, source: str = "user"): super().__init__(); self.is_full_refresh = is_full_refresh; self.source = source

class WorkspaceAction(Message):
    def __init__(self, action_id: str, action_uuid: str, params: Optional[Dict[str, Any]] = None):
        super().__init__()
        self.action_id = action_id
        self.action_uuid = action_uuid
        self.params = params

class WorkspaceActionCompleted(Message): pass

class RunsDataChanged(Message): pass
class ArenaLog(Message):
    def __init__(self, line: str): super().__init__(); self.line = line
class ArenaResult(Message):
    def __init__(self, result: Dict[str, Any]): super().__init__(); self.result = result
class ArenaFrameUpdate(Message):
    def __init__(self, game_state: Union[np.ndarray, Dict[str, Any]]):
        super().__init__()
        self.game_state = game_state

class HighScoreAchieved(Message):
    def __init__(self, new_score: float): super().__init__(); self.new_score = new_score

class LiveVideoAvailable(Message):
    def __init__(self, video_path: str):
        super().__init__()
        self.video_path = video_path

class LaunchTraining(Message):
    def __init__(self, command: List[str], temp_config_path: str, is_marl: bool,
                 ipc_port: Optional[int], run_output_dir: Optional[str],
                 checkpoint_to_load_path: Optional[str] = None,
                 output_dir_override: Optional[str] = None) -> None:
        super().__init__()
        self.command = command
        self.temp_config_path = temp_config_path
        self.is_marl = is_marl
        self.ipc_port = ipc_port
        self.run_output_dir = run_output_dir
        self.checkpoint_to_load_path = checkpoint_to_load_path
        self.output_dir_override = output_dir_override

class PresetsModified(Message): pass
class RemoveFromQuickParams(Message):
    def __init__(self, path: str): super().__init__(); self.path = path
class AddToQuickParams(Message):
    def __init__(self, path: str): super().__init__(); self.path = path
class SwitchTab(Message):
    def __init__(self, tab_id: str) -> None: super().__init__(); self.tab_id = tab_id
class SetupFinetuneUI(Message):
    def __init__(self, base_run_id: str):
        super().__init__()
        self.base_run_id = base_run_id

class BenchmarkLog(Message):
    def __init__(self, line: str): super().__init__(); self.line = line
class BenchmarkUpdate(Message):
    def __init__(self, payload: Dict[str, Any]): super().__init__(); self.payload = payload
class BenchmarkCompleted(Message):
    def __init__(self, success: bool, final_metrics: Optional[Dict[str, Any]] = None, config: Optional[Dict[str, Any]] = None):
        super().__init__(); self.success = success; self.final_metrics = final_metrics; self.config = config
