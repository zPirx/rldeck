import json
import os
from pathlib import Path
from fastapi import APIRouter, Request

router = APIRouter(prefix="/api/settings", tags=["Settings"])
SETTINGS_FILE = Path("data/user_config/settings.json")

DEFAULT_SETTINGS = {
    # Output
    "output_resolution_str": "320x320",
    "save_final_videos": True,
    "save_interim_videos": False,
    "video_interval_episodes": 500,
    "save_final_checkpoint": True,
    "save_interim_checkpoints": False,
    "checkpoint_interval_episodes": 500,
    "save_interim_summaries": False,
    "run_summary_interval_episodes": 100,
    "overwrite_on_resume": False,
    "delete_on_interrupt": True,
    # Application
    "user_id": "user1",
    "agent_name": "Alice",
    "autosave_quick_params": False,
    "startup_layout": "",
    "llm_endpoint": "http://127.0.0.1:8080",
    "enable_gpu_training": False,
    "enable_mixed_precision": False,
    # UI
    "popup_verbosity": "all",
    "auto_switch_to_live_session": False,
    "enable_event_log": True,
    # Renderer
    "snake_style": "classic",
    "particle_effect": "none",
    "pulse_effect": "none",
    # Debug
    "filter_tf_noise": True,
    "filter_ipc_from_log": True,
    # Autopilot guardrails
    "autopilot_guardrails": {
        "require_confirmation_for_delete": True,
        "require_confirmation_for_start": False,
        "require_confirmation_for_stop": False,
        "max_tool_rounds": 10,
        "max_consecutive_runs": 5,
    },
    # Sound / notification system
    "sound_master_enabled": False,
    "sound_master_volume": 0.8,
    "sound_levels": {
        "0": {"enabled": True,  "file": "", "label": "Training"},
        "1": {"enabled": True,  "file": "", "label": "Autopilot"},
        "2": {"enabled": True,  "file": "", "label": "System"},
        "3": {"enabled": True,  "file": "", "label": "Critical"},
    },
    "sound_events": {},
}


def _load() -> dict:
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r") as f:
                saved = json.load(f)
            # Deep merge for nested dicts
            merged = dict(DEFAULT_SETTINGS)
            for k, v in saved.items():
                if isinstance(v, dict) and isinstance(merged.get(k), dict):
                    merged[k] = {**merged[k], **v}
                else:
                    merged[k] = v
            return merged
        except Exception:
            pass
    return dict(DEFAULT_SETTINGS)


@router.get("")
async def get_settings():
    return _load()


# Accept both POST and PUT — SettingsTab.tsx uses PUT
@router.post("")
@router.put("")
async def save_settings(request: Request):
    data = await request.json()
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    # Deep-merge incoming over what's on disk so independent whole-blob/delta
    # writers (SettingsTab + the usePersistentState hook) never clobber keys.
    current = {}
    if SETTINGS_FILE.exists():
        try:
            with open(SETTINGS_FILE, "r") as f:
                current = json.load(f)
        except Exception:
            current = {}
    for k, v in data.items():
        if isinstance(v, dict) and isinstance(current.get(k), dict):
            current[k] = {**current[k], **v}
        else:
            current[k] = v
    with open(SETTINGS_FILE, "w") as f:
        json.dump(current, f, indent=2)
    return {"ok": True}
