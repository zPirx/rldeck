# src/core/config_loader.py

import os
from typing import Dict, Any, List

from src.core.preset_manager import PresetManager, PresetError

class ConfigLoaderError(Exception):
    """Custom exception for configuration loading errors."""
    pass

class ConfigLoader:
    def __init__(self):
        """
        Initializes the ConfigLoader.
        """
        self.preset_manager = PresetManager()

    def load_run_config(self, filepath: str) -> Dict[str, Any]:
        """
        Loads a run configuration from a YAML or JSON file, handling inheritance.

        Args:
            filepath: Absolute or relative path to the main configuration file.

        Returns:
            A dictionary representing the fully resolved configuration.

        Raises:
            ConfigLoaderError: If any error occurs during loading or parsing.
        """
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Configuration file not found: {filepath}")
        if not os.path.isfile(filepath):
            raise ConfigLoaderError(f"Configuration path is not a file: {filepath}")

        try:
            # The top-level file is treated like a preset, but it's loaded directly
            # by its full path.
            config = self.preset_manager._load_raw_config_from_file(filepath)

            # If the main config specifies a base preset, we use the manager
            # to load and merge it.
            if "_base_preset" in config:
                base_preset_name = config.pop("_base_preset")
                base_config = self.preset_manager.get_full_config(base_preset_name)
                config = self.preset_manager._deep_merge_dicts(base_config, config)

            print(f"[ConfigLoader] Successfully loaded configuration from: {filepath}", flush=True)
            return config

        except PresetError as e:
            raise ConfigLoaderError(f"Error loading presets for '{filepath}': {e}") from e
        except Exception as e:
            raise ConfigLoaderError(f"An unexpected error occurred while loading configuration file '{filepath}': {e}") from e
