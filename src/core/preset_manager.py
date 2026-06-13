# src/core/preset_manager.py

import os
import yaml
import json
from typing import Dict, Any, List, Optional
from collections.abc import Mapping
import pathlib

_PROJECT_ROOT = pathlib.Path(__file__).parent.parent.parent
_PRESET_DIRECTORIES = [
    str(_PROJECT_ROOT / "presets"),
    str(_PROJECT_ROOT / "workspace" / "presets"),
]

class PresetError(Exception):
    """Custom exception for preset loading errors."""
    pass

class PresetManager:
    """
    Manages loading and merging of hierarchical configuration presets from multiple directories.
    """
    def __init__(self):
        self.preset_directories = [d for d in _PRESET_DIRECTORIES if os.path.isdir(d)]
        if not self.preset_directories:
            print(f"Warning [PresetManager]: No valid preset directories found or provided.")
        self._preset_cache: Dict[str, Dict[str, Any]] = {}

    def discover_presets(self) -> List[str]:
        """Scans configured directories and returns a list of dot-separated preset names."""
        presets = set()
        for base_dir in self.preset_directories:
            for root, _, files in os.walk(base_dir):
                for filename in files:
                    if filename.endswith(('.yaml', '.yml', '.json')):
                        full_path = os.path.join(root, filename)
                        relative_path = os.path.relpath(full_path, base_dir)
                        preset_name = os.path.splitext(relative_path)[0].replace(os.sep, '.')
                        presets.add(preset_name)
        return sorted(list(presets))

    def _find_preset_path(self, preset_name_or_path: str) -> Optional[str]:
        """
        Finds the absolute path for a given preset name or verifies an existing path.
        """
        if os.path.isfile(preset_name_or_path):
            return os.path.abspath(preset_name_or_path)

        relative_path = preset_name_or_path.replace('.', os.sep).replace('/', os.sep)
        for directory in self.preset_directories:
            for ext in ['.yaml', '.yml', '.json']:
                path = os.path.join(directory, f"{relative_path}{ext}")
                if os.path.exists(path):
                    return path
        return None

    def _load_raw_config_from_file(self, filepath: str) -> Dict[str, Any]:
        """Loads a single config file without processing inheritance."""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                if filepath.endswith((".yaml", ".yml")):
                    return yaml.safe_load(f) or {}
                elif filepath.endswith(".json"):
                    return json.load(f) or {}
        except (yaml.YAMLError, json.JSONDecodeError) as e:
            raise PresetError(f"Error parsing file '{filepath}': {e}") from e
        except FileNotFoundError:
            raise PresetError(f"File not found: {filepath}")
        return {}

    def _deep_merge_dicts(self, base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        """Recursively merges two dictionaries."""
        result = base.copy()
        for key, value in override.items():
            if isinstance(value, Mapping) and key in result and isinstance(result[key], Mapping):
                result[key] = self._deep_merge_dicts(result[key], value)
            else:
                result[key] = value
        return result

    def get_full_config(self, preset_name_or_path: str) -> Dict[str, Any]:
        """
        Loads a preset (and all its parents) by name or direct path,
        merging them into a single config.
        """
        cache_key = preset_name_or_path if not os.path.isabs(preset_name_or_path) else os.path.basename(preset_name_or_path)

        if cache_key in self._preset_cache:
            return self._preset_cache[cache_key].copy()

        filepath = self._find_preset_path(preset_name_or_path)
        if not filepath:
            raise PresetError(f"Preset '{preset_name_or_path}' not found in any of the directories: {self.preset_directories}")

        config = self._load_raw_config_from_file(filepath)

        if "_base_preset" in config:
            base_preset_name = config.pop("_base_preset")
            if not isinstance(base_preset_name, str):
                raise PresetError(f"'_base_preset' in '{preset_name_or_path}' must be a string.")

            base_config = self.get_full_config(base_preset_name)
            config = self._deep_merge_dicts(base_config, config)

        self._preset_cache[cache_key] = config
        return config.copy()
