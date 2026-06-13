# src/config/manager.py


import os
import yaml
import copy
from typing import Dict, Any, Optional
from pathlib import Path
from src.config.schema import RunConfig

class ConfigManager:
    def __init__(self, definitions_root: str = "presets", presets_root: str = "presets"):
        self.definitions_root = Path(definitions_root)  # unified: both point to presets/
        self.presets_root = Path(presets_root)  # unified: both point to presets/

    def load_config(self, path_or_name: str) -> RunConfig:
        """Loads a config, resolves inheritance, returns valid RunConfig."""
        raw_dict = self._load_raw_dict_recursive(path_or_name)
        # Run legacy migration *after* full merge to catch all cases
        raw_dict = self._migrate_legacy_structure(raw_dict)
        return RunConfig(**raw_dict)

    def get_full_config_dict(self, path_or_name: str) -> Dict[str, Any]:
        """Returns the fully resolved dictionary without Pydantic validation."""
        raw_dict = self._load_raw_dict_recursive(path_or_name)
        return self._migrate_legacy_structure(raw_dict)

    def _migrate_legacy_structure(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Injects ruleset_id from 'game_setup.ruleset' into 'game_setup.ruleset_params'
        if missing, to satisfy new schema validation.
        """
        game_setup = config.get("game_setup", {})
        ruleset_legacy = game_setup.get("ruleset")

        # Check both keys (YAML uses ruleset_params, schema uses ruleset_settings alias)
        ruleset_params = game_setup.get("ruleset_params", game_setup.get("ruleset_settings", {}))

        if ruleset_legacy and not ruleset_params.get("ruleset_id"):
            ruleset_params["ruleset_id"] = ruleset_legacy

            # Update the dictionary in place
            if "ruleset_params" in game_setup:
                game_setup["ruleset_params"] = ruleset_params
            else:
                game_setup["ruleset_settings"] = ruleset_params

        # Cleanup grid_size if it got double-quoted by the WebUI Quick Params bug
        grid_size = game_setup.get("grid_size")
        if isinstance(grid_size, str):
            if (grid_size.startswith('"') and grid_size.endswith('"')) or (grid_size.startswith("'") and grid_size.endswith("'")):
                game_setup["grid_size"] = grid_size[1:-1]

        # --- V3 Migration shim: handle any pre-migration checkpoints/presets ---
        config = self._migrate_v3_structure(config)

        return config

    def _migrate_v3_structure(self, config: dict) -> dict:
        """
        Idempotent shim that upgrades pre-V3 schema fields on load.
        Handles checkpoints that were not processed by migrate_v3.py.
        """
        BUILDER_MAP = {
            "standard_mlp": "feedforward",
            "attention_mlp": "attention",
            "marl_actor_mlp": "marl_actor",
            "marl_critic_mlp": "marl_critic",
            "qmix_mixer": "qmix",
        }

        networks = config.get("networks", {})
        for net_block in networks.values():
            if not isinstance(net_block, dict):
                continue

            # Builder value rename
            if net_block.get("builder") in BUILDER_MAP:
                net_block["builder"] = BUILDER_MAP[net_block["builder"]]

            # Teleport noisy_layers from dense_layers block → agent.hyperparameters
            dense = net_block.get("dense_layers", {})
            for old_key in ("use_noisy_dense_on_last_n_layers", "noisy_layers"):
                if old_key in dense:
                    noisy_val = dense.pop(old_key)
                    hp = config.setdefault("agent", {}).setdefault("hyperparameters", {})
                    if "noisy_layers" not in hp:
                        hp["noisy_layers"] = noisy_val
                    break

            # Replay buffer type rename
            rb = config.get("training", {}).get("replay_buffer", {})
            if isinstance(rb, dict) and rb.get("type") == "per":
                rb["type"] = "prioritized"

        return config

    def _resolve_path(self, name: str) -> Path:
        if os.path.isfile(name): return Path(name)
        rel_path = name.replace(".", "/")
        if not rel_path.endswith(".yaml"): rel_path += ".yaml"
        roots = [self.definitions_root, self.presets_root]
        for root in roots:
            candidate = root / rel_path
            if candidate.exists(): return candidate
            if "/" not in name:
                 matches = list(root.rglob(f"{name}.yaml"))
                 if matches: return matches[0]
        raise FileNotFoundError(f"Config '{name}' not found in config roots.")

    def _load_raw_dict_recursive(self, name: str) -> Dict[str, Any]:
        path = self._resolve_path(name)
        with open(path, 'r') as f:
            current_cfg = yaml.safe_load(f) or {}

        base_name = current_cfg.get("_base_")
        if base_name:
            base_cfg = self._load_raw_dict_recursive(base_name)
            merged_cfg = self._deep_merge(base_cfg, current_cfg)
            return merged_cfg

        return current_cfg

    def _deep_merge(self, base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        result = copy.deepcopy(base)
        for key, value in override.items():
            if isinstance(value, dict) and key in result and isinstance(result[key], dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result
