# apps/rldeck/api/routers/training.py
#
# Phase 2 additions
# -----------------
# GET  /api/train/presets/{preset_name}/yaml  — read raw YAML for Monaco editor
# PUT  /api/train/presets/{preset_name}/yaml  — write edited YAML back to disk
# GET  /api/train/definitions                 — list definition configs
# All original endpoints unchanged.

import os
from pathlib import Path
from typing import List, Dict, Any, Optional

import yaml
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.config.manager import ConfigManager
from src.utils.metadata_manager import MetadataManager
from apps.rldeck.api.services.training_manager import training_manager

router = APIRouter(prefix="/api/train", tags=["Training"])

ARCH_TEMPLATES = {
    "feedforward": {
        "builder": "feedforward",
        "q_head_config": {"layers":[{"units": 64, "activation": "relu"}]},
        "dense_layers": {"layers":[{"units": 256, "activation": "relu"}, {"units": 256, "activation": "relu"}]}
    },
    "vision_cnn": {
        "builder": "feedforward",
        "feature_input_type": "image",
        "conv_layers": {
            "flatten_output": True,
            "layers":[
                {"filters": 32, "kernel_size": 3, "strides": 1, "padding": "same", "activation": "relu"},
                {"filters": 64, "kernel_size": 3, "strides": 1, "padding": "valid", "activation": "relu"}
            ]
        },
        "dense_layers": {"layers":[{"units": 256, "activation": "relu"}]}
    },
    "vision_cnn_rainbow": {
        "builder": "feedforward",
        "feature_input_type": "image",
        "conv_layers": {
            "flatten_output": True,
            "layers":[
                {"filters": 32, "kernel_size": 3, "strides": 1, "padding": "same", "activation": "relu"},
                {"filters": 64, "kernel_size": 3, "strides": 1, "padding": "valid", "activation": "relu"},
                {"filters": 64, "kernel_size": 2, "strides": 1, "padding": "valid", "activation": "relu"}
            ]
        },
        "dense_layers": {
            "layers":[{"units": 512, "activation": "relu"}]
        },
        "dueling_head": {
            "value_stream": {"layers":[{"units": 128, "activation": "relu"}]},
            "advantage_stream": {"layers":[{"units": 128, "activation": "relu"}]}
        },
        "c51_head": {
            "layers":[{"units": 256, "activation": "relu"}]
        }
    }
}


# ── Original endpoints (unchanged) ────────────────────────────────────────────

@router.get("/presets")
async def list_presets():
    """Returns all available training presets found on disk."""
    db = MetadataManager()
    db.rescan_presets()
    return db.find_presets(query="%")


class StartRunRequest(BaseModel):
    overrides: Optional[Dict[str, Any]] = None
    config_yaml: Optional[str] = None

@router.post("/start")
async def start_training(preset_name: str, body: Optional[StartRunRequest] = None):
    """Start a training run based on a preset name, optionally with temporary memory overrides."""
    try:
        config_manager = ConfigManager()

        if body and (body.overrides or body.config_yaml):
            if body.config_yaml:
                raw_config = yaml.safe_load(body.config_yaml)
            else:
                raw_config = config_manager.get_full_config_dict(preset_name)

            if body.overrides:
                def set_nested(d: dict, keys: list, value):
                    for k in keys[:-1]:
                        d = d.setdefault(k, {})
                    d[keys[-1]] = value

                KEY_MAP = {
                    "num_episodes":["training", "num_episodes"],
                    "total_episodes":         ["training", "num_episodes"],
                    "learning_rate":          ["agent", "hyperparameters", "learning_rate"],
                    "epsilon":["agent", "hyperparameters", "epsilon_end"],
                    "gamma":["agent", "hyperparameters", "gamma"],
                    "n_step":                 ["agent", "hyperparameters", "n_step"],
                    "train_frequency_steps":  ["training", "train_frequency_steps"],
                    "batch_size":             ["training", "batch_size"],
                    "reward_food":["game_setup", "ruleset_settings", "reward_food"],
                    "reward_death":["game_setup", "ruleset_settings", "reward_death"],
                    "reward_step":["game_setup", "ruleset_settings", "reward_step"],
                    "reward_closer":["game_setup", "ruleset_settings", "reward_closer"],
                    "reward_further":["game_setup", "ruleset_settings", "reward_further"],
                    "max_steps_food_factor":["game_setup", "ruleset_settings", "max_steps_food_factor"],
                    "curriculum_stage":       ["training", "curriculum", "current_stage"],
                    "noisy_layers":           ["agent", "hyperparameters", "noisy_layers"],
                    "terminal_rewards_only": ["game_setup", "ruleset_settings", "terminal_rewards_only"],
                    "reward_survival_scaling":["game_setup", "ruleset_settings", "reward_survival_scaling"],
                }

                for key, value in body.overrides.items():
                    parsed_val = value
                    if isinstance(value, str):
                        val_str = value.strip()
                        if (val_str.startswith('"') and val_str.endswith('"')) or (val_str.startswith("'") and val_str.endswith("'")):
                            val_str = val_str[1:-1]
                        if val_str.lower() == 'true': parsed_val = True
                        elif val_str.lower() == 'false': parsed_val = False
                        else:
                            try: parsed_val = int(val_str)
                            except ValueError:
                                try: parsed_val = float(val_str)
                                except ValueError: parsed_val = val_str

                    if key == "agent.network" or key.endswith(".network"):
                        arch_id = parsed_val
                        if arch_id in ARCH_TEMPLATES:
                            if "networks" not in raw_config:
                                raw_config["networks"] = {}
                            if arch_id not in raw_config["networks"]:
                                raw_config["networks"][arch_id] = ARCH_TEMPLATES[arch_id]

                    yaml_path = KEY_MAP.get(key)
                    if yaml_path:
                        set_nested(raw_config, yaml_path, parsed_val)
                    else:
                        parts = key.split(".")
                        if len(parts) > 1:
                            set_nested(raw_config, parts, parsed_val)
                        else:
                            def recursive_update(d, k, v):
                                found = False
                                if isinstance(d, dict):
                                    if k in d: d[k] = v; found = True
                                    for val in d.values():
                                        if recursive_update(val, k, v): found = True
                                elif isinstance(d, list):
                                    for item in d:
                                        if recursive_update(item, k, v): found = True
                                return found
                            recursive_update(raw_config, key, parsed_val)

            # Ensure the run metadata reflects the preset it was launched from
            raw_config["_base_preset_name_for_logging"] = preset_name
            from src.config.schema import RunConfig
            run_config = RunConfig(**raw_config)
        else:
            run_config = config_manager.load_config(preset_name)

        if training_manager.is_running():
            raise HTTPException(
                status_code=400, detail="A trainer is already running."
            )

        training_manager.start_run(run_config, preset_name=preset_name)
        return {
            "status": "success",
            "message": f"Started {preset_name}",
            "run_id": run_config.metadata.run_name_prefix,
        }
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Internal Trainer Error: {str(e)}"
        )


@router.post("/stop")
async def stop_training():
    if not training_manager.is_running():
        return {"message": "No active run."}
    training_manager.stop_run()
    return {"message": "Stop signal sent to trainer process."}


# run_deck.sh without --gpu exports CUDA_VISIBLE_DEVICES=-1; read once at import, before a CPU run sets it as well.
GPU_ON = os.environ.get("CUDA_VISIBLE_DEVICES", "").strip() != "-1"
GPU_HINT = "" if GPU_ON else "GPU off - start rldeck with ./run_deck.sh --gpu"


@router.get("/status")
async def get_status():
    status = training_manager.get_status()
    trainer = getattr(training_manager, "_trainer", None)
    if trainer is not None:
        status["buffer_size"] = getattr(trainer, "current_buffer_size", 0)
        status["min_buffer"]  = getattr(trainer, "min_buffer_size", 0)
    status["gpu"] = {"on": GPU_ON, "hint": GPU_HINT}
    return status


@router.get("/logs")
async def get_logs():
    """Returns any new log lines since the last check (polling fallback)."""
    return {"logs": training_manager.get_new_logs()}


# ── Phase 2: YAML editor endpoints ────────────────────────────────────────────

PRESET_ROOTS = [
    Path("presets"),
    Path("workspace/presets"),
]


def _resolve_preset_path(preset_name: str) -> Path:
    """Find the YAML file for a preset name, searching all roots."""
    rel = preset_name.replace(".", "/")
    for root in PRESET_ROOTS:
        for suffix in [".yaml", ".yml"]:
            candidate = root / (rel + suffix)
            if candidate.exists():
                return candidate
    # Last resort: glob search
    for root in PRESET_ROOTS:
        matches = list(root.rglob(f"{Path(rel).name}.yaml"))
        if matches:
            return matches[0]
    raise FileNotFoundError(f"Preset '{preset_name}' not found on disk.")


@router.get("/presets/{preset_name:path}/yaml")
async def get_preset_yaml(preset_name: str) -> Dict[str, Any]:
    """
    Return the raw YAML content of a preset file for the Monaco editor.

    Response: {"yaml": "<raw yaml string>", "path": "<relative file path>"}
    """
    try:
        path = _resolve_preset_path(preset_name)
        content = path.read_text(encoding="utf-8")
        return {"yaml": content, "path": str(path)}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class YamlWriteRequest(BaseModel):
    yaml: str


@router.put("/presets/{preset_name:path}/yaml")
async def save_preset_yaml(preset_name: str, body: YamlWriteRequest) -> Dict[str, Any]:
    """
    Persist edited YAML content back to disk.
    Creates the file in configs/presets/ if it does not exist yet (used by duplicate).
    """
    try:
        try:
            yaml.safe_load(body.yaml)
        except yaml.YAMLError as e:
            raise HTTPException(status_code=422, detail=f"Invalid YAML syntax: {e}")

        # Try to find existing file; if not found, create in presets root
        try:
            path = _resolve_preset_path(preset_name)
        except FileNotFoundError:
            # New preset — infer subfolder from the preset_name path segments
            # e.g. "snake/single/my_copy" → configs/presets/snake/single/my_copy.yaml
            presets_dir = Path("presets")
            rel = Path(preset_name)
            target_dir = presets_dir / rel.parent if rel.parent != Path(".") else presets_dir
            target_dir.mkdir(parents=True, exist_ok=True)
            path = target_dir / f"{rel.name}.yaml"

        path.write_text(body.yaml, encoding="utf-8")
        return {"status": "saved", "path": str(path)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/definitions")
async def list_definitions() -> List[Dict[str, str]]:
    """List all definition configs (non-preset, canonical configs)."""
    root = Path("presets")
    if not root.exists():
        return []
    results = []
    for f in sorted(root.rglob("*.yaml")):
        rel = f.relative_to(root)
        name = str(rel.with_suffix("")).replace(os.sep, "/")
        results.append({"name": name, "path": str(f)})
    return results


class TuneRequest(BaseModel):
    target: str   # e.g. "learning_rate", "epsilon", "total_episodes"
    value: float


@router.post("/tune")
async def live_tune(body: TuneRequest) -> Dict[str, Any]:
    """
    Send a live hyperparameter update to the running trainer via IPC.
    Mirrors TUI LiveTuningControls behavior.
    """
    if not training_manager.is_running():
        raise HTTPException(status_code=400, detail="No active training run.")

    cmd = "set_episodes" if body.target == "total_episodes" else "update_live_hyperparameter"
    training_manager.send_ipc_command({"command": cmd, "target": body.target, "value": body.value})
    return {"status": "sent", "target": body.target, "value": body.value}



class QuickParamPatch(BaseModel):
    overrides: Dict[str, Any]


@router.patch("/presets/{preset_name:path}/quick-params")
async def patch_preset_quick_params(
    preset_name: str, body: QuickParamPatch
) -> Dict[str, Any]:
    """
    Apply quick param overrides to a preset YAML file.
    """
    import yaml as _yaml

    # Simple key → YAML path mapping
    KEY_MAP = {
        "num_episodes":           ["training", "num_episodes"],
        "total_episodes":         ["training", "num_episodes"],
        "learning_rate":          ["agent", "hyperparameters", "learning_rate"],
        "epsilon":["agent", "hyperparameters", "epsilon_end"],
        "gamma":                  ["agent", "hyperparameters", "gamma"],
        "n_step":                 ["agent", "hyperparameters", "n_step"],
        "train_frequency_steps":  ["training", "train_frequency_steps"],
        "batch_size":["training", "batch_size"],
        "reward_food":["game_setup", "ruleset_settings", "reward_food"],
        "reward_death":["game_setup", "ruleset_settings", "reward_death"],
        "reward_step":["game_setup", "ruleset_settings", "reward_step"],
        "reward_closer":["game_setup", "ruleset_settings", "reward_closer"],
        "reward_further":["game_setup", "ruleset_settings", "reward_further"],
        "max_steps_food_factor":["game_setup", "ruleset_settings", "max_steps_food_factor"],
        "curriculum_stage":["training", "curriculum", "current_stage"],
        "noisy_layers":           ["agent", "hyperparameters", "noisy_layers"],
        "terminal_rewards_only": ["game_setup", "ruleset_settings", "terminal_rewards_only"],
        "reward_survival_scaling":   ["game_setup", "ruleset_settings", "reward_survival_scaling"],
    }

    try:
        path = _resolve_preset_path(preset_name)
        cfg = _yaml.safe_load(path.read_text())

        def set_nested(d: dict, keys: list, value):
            for k in keys[:-1]:
                d = d.setdefault(k, {})
            if isinstance(value, str):
                val_str = value.strip()
                if (val_str.startswith('"') and val_str.endswith('"')) or (val_str.startswith("'") and val_str.endswith("'")):
                    val_str = val_str[1:-1]
                if val_str.lower() == 'true': parsed = True
                elif val_str.lower() == 'false': parsed = False
                else:
                    try: parsed = int(val_str)
                    except ValueError:
                        try: parsed = float(val_str)
                        except ValueError: parsed = val_str
                d[keys[-1]] = parsed
            else:
                d[keys[-1]] = value

        applied =[]
        for key, value in body.overrides.items():
            if key == "agent.network" or key.endswith(".network"):
                arch_id = value
                if arch_id in ARCH_TEMPLATES:
                    if "networks" not in cfg:
                        cfg["networks"] = {}
                    if arch_id not in cfg["networks"]:
                        cfg["networks"][arch_id] = ARCH_TEMPLATES[arch_id]

            yaml_path = KEY_MAP.get(key)
            if yaml_path:
                set_nested(cfg, yaml_path, value)
                applied.append(key)
            else:
                parts = key.split(".")
                if len(parts) > 1:
                    set_nested(cfg, parts, value)
                    applied.append(key)
                else:
                    # SAFE YAML ARRAY RESOLUTION: Recursively find and update unique keys
                    def recursive_update(d, k, v):
                        found = False
                        if isinstance(d, dict):
                            if k in d:
                                if isinstance(v, str):
                                    val_str = v.strip()
                                    if (val_str.startswith('"') and val_str.endswith('"')) or (val_str.startswith("'") and val_str.endswith("'")):
                                        val_str = val_str[1:-1]
                                    if val_str.lower() == 'true': parsed = True
                                    elif val_str.lower() == 'false': parsed = False
                                    else:
                                        try: parsed = int(val_str)
                                        except ValueError:
                                            try: parsed = float(val_str)
                                            except ValueError: parsed = val_str
                                    d[k] = parsed
                                else:
                                    d[k] = v
                                found = True
                            for val in d.values():
                                if recursive_update(val, k, v): found = True
                        elif isinstance(d, list):
                            for item in d:
                                if recursive_update(item, k, v): found = True
                        return found

                    if recursive_update(cfg, key, value):
                        applied.append(key)

        path.write_text(_yaml.dump(cfg, default_flow_style=False, allow_unicode=True))
        return {"status": "patched", "applied": applied}

    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/presets/{preset_name:path}")
async def delete_preset(preset_name: str):
    """Permanently delete a user preset. MetadataManager handles the is_default lock."""
    db = MetadataManager()
    success, error = db.delete_preset(preset_name)
    if not success:
        # This triggers if it's a default/protected preset
        raise HTTPException(status_code=400, detail=error)
    return {"status": "deleted", "preset": preset_name}

@router.post("/finish")
async def finish_training():
    from apps.rldeck.api.services.training_manager import training_manager
    if not training_manager.is_running():
        return {"message": "No active run."}
    training_manager.send_ipc_command({"command": "request_stop_graceful"})
    return {"message": "Graceful stop signal sent."}
