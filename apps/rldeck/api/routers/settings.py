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
    # Autopilot inference (sampling; panel-local)
    "autopilot_inference": {
        "temperature": 0.6,
        "top_p": 0.95,
        "max_tokens": 4096,
        "enable_thinking": False,
        "thinking_budget": -1,
        "compact_threshold": 24000,
    },
    # Autopilot UI (panel-local one-time config)
    "autopilot_ui": {
        "chat_font_size": 12,
        "input_rows": 2,
        "serverlog_rows": 8,
        "serverlog_font": 9,
    },
    # Autopilot clipboard / export
    "autopilot_clipboard": {
        "include_tools": True,
        "include_thinking": True,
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
    with open(SETTINGS_FILE, "w") as f:
        json.dump(data, f, indent=2)
    return {"ok": True}
