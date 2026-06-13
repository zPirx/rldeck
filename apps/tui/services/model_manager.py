# apps/tui/services/model_manager.py
import os
import yaml
import pathlib
from typing import List, Dict, Any, Optional

class ModelManagerError(Exception):
    """Custom exception for the ModelManager."""
    pass

class ModelManager:
    """
    Manages the discovery and loading of LLM model
    definition files from the user workspace.
    """

    def __init__(self, models_dir: str = "workspace/models"):
        # CHANGED: Now points to workspace/models
        self.models_dir = pathlib.Path(models_dir)
        self.available_models: Dict[str, Dict[str, Any]] = {}

        if not self.models_dir.is_dir():
            self.models_dir.mkdir(parents=True, exist_ok=True)

        self.scan_and_load_models()

    def scan_and_load_models(self):
        """
        Scans the models directory for .yaml files and loads them into memory.
        """
        self.available_models.clear()
        if not self.models_dir.exists():
            return

        for yaml_file in sorted(self.models_dir.glob("*.yaml")):
            try:
                with open(yaml_file, 'r', encoding='utf-8') as f:
                    content = yaml.safe_load(f)

                if not isinstance(content, dict):
                    continue

                # Use the display name as the key for the UI
                model_name = content.get("model_name")
                if not model_name:
                    continue

                self.available_models[model_name] = content

            except Exception as e:
                print(f"[ModelManager] Error loading {yaml_file.name}: {e}")

    def get_available_model_names(self) -> List[str]:
        """Returns names for all models in workspace/models/."""
        return list(self.available_models.keys())

    def get_model_config(self, model_name: str) -> Optional[Dict[str, Any]]:
        return self.available_models.get(model_name)
