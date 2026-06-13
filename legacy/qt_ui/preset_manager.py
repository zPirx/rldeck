# qt_ui/preset_manager.py

import os
import yaml
from pathlib import Path

class PresetManager:
    def __init__(self, base_path: str):
        self.base_path = Path(base_path)
        # --- MODIFIED: Point to the correct directories ---
        self.configs_path = self.base_path / "configs"
        self.user_presets_path = self.base_path / "workspace" / "presets"

    def discover_presets(self) -> dict:
        """
        Scans configs/ and workspace/presets/ for .yaml files and categorizes them.
        Returns a dictionary structured for a QTreeView or similar widget.
        """
        presets = {
            "Official Presets": self._find_presets_in(self.configs_path),
            "User & LLM Presets": self._find_presets_in(self.user_presets_path),
        }
        return presets

    def _find_presets_in(self, directory: Path) -> dict:
        """Recursively finds .yaml files in a directory."""
        presets_dict = {}
        if not directory.is_dir():
            return presets_dict

        for entry in directory.iterdir():
            if entry.is_dir():
                presets_dict[entry.name] = self._find_presets_in(entry)
            elif entry.is_file() and entry.suffix in ['.yaml', '.yml']:
                presets_dict[entry.stem] = str(entry.resolve())
        return presets_dict

    def load_preset(self, path: str) -> dict:
        """
        Loads a preset from a YAML file, recursively merging base presets.
        """
        preset_path = Path(path)
        if not preset_path.is_file():
            raise FileNotFoundError(f"Preset file not found: {path}")

        with open(preset_path, 'r') as f:
            config = yaml.safe_load(f)

        if '_base_preset' in config:
            base_path_str = config['_base_preset']
            # Base path is relative to the current preset's directory
            base_path = preset_path.parent / base_path_str
            base_config = self.load_preset(str(base_path.resolve()))
            config = self._deep_merge(base_config, config)

        return config

    def _deep_merge(self, base: dict, overrides: dict) -> dict:
        """
        Recursively merges two dictionaries. Overrides' values take precedence.
        """
        result = base.copy()
        for key, value in overrides.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def save_preset(self, live_config: dict, base_config_path: str, new_preset_name: str):
        """
        (Phase 2) Performs an intelligent save, creating a minimal preset file.
        """
        print("Saving preset (not implemented in Phase 1)")
        # 1. Load the base_config using load_preset.
        # 2. Deeply compare live_config with base_config.
        # 3. Generate a new dict containing only the differences.
        # 4. Add the _base_preset key.
        # 5. Save to a new file in workspace/presets/.
        pass
