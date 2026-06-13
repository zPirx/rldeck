# apps/tui/ui/view_models.py
import yaml
import os
import logging
import re
import copy
from typing import Dict, Any, List, Optional, Tuple, Set, Union

from pydantic import ValidationError
import json
from textual.app import App
from rich.markup import escape

from src.config.manager import ConfigManager
from src.config.schema import RunConfig
from src.core.component_registry import RULE_REGISTRY, ALGORITHM_REGISTRY, RULESET_REGISTRY
from src.models.model_factory import ModelFactory
from src.utils.metadata_manager import MetadataManager
from src.utils.config_utils import coerce_value
from .messages import ConfigChanged

logger = logging.getLogger(__name__)

# Parameters that, if changed, usually prevent a direct 'resume' and require a 'finetune'
UNSAFE_RESUME_PARAMETERS = {
    "agent.network",
    "agent.perception",
    "training.replay_buffer",
    "game_setup.ruleset_settings"
}

class ConfigViewModel:
    """
    The central state manager for the TUI's configuration editing.
    Acts as a bridge between the Pydantic schemas, the YAML files, and the UI trees.
    """
    def __init__(self, model_factory: ModelFactory, app_bus: App):
        self.config_manager = ConfigManager()
        self.metadata_manager = MetadataManager()
        self.model_factory = model_factory
        self.app_bus = app_bus

        # State management
        self._last_saved_config_dict: Optional[Dict[str, Any]] = None
        self._draft_config: Optional[RunConfig] = None
        self._changed_paths: Set[str] = set()

        self.selected_preset: Optional[str] = None
        self.base_preset_name: Optional[str] = None
        self.last_error: str = ""

        # Continuation state (for Fine-Tune Lab)
        self.base_run_id_for_continuation: Optional[str] = None
        self.checkpoint_path_for_continuation: Optional[str] = None

    @property
    def run_config(self) -> Optional[RunConfig]:
        """Returns the current validated Pydantic RunConfig object."""
        return self._draft_config

    @property
    def is_dirty(self) -> bool:
        """True if there are uncommitted changes in the staging area."""
        return bool(self._changed_paths)

    @property
    def changed_paths(self) -> Set[str]:
        """Returns the set of dot-notation paths that have been modified."""
        return self._changed_paths

    @property
    def live_config_dict(self) -> Dict[str, Any]:
        """Returns a dictionary representation of the current working draft."""
        if not self._draft_config:
            return {}
        # exclude internal fields to keep the exported/displayed dict clean
        return self._draft_config.model_dump(mode='json', exclude={"internal_resolved_output_dir"})

    # --- Helper Methods ---

    def _get_nested_dict(self, data: Union[Dict, List, RunConfig], path: str) -> Optional[Any]:
        """Safely retrieves a value from a deeply nested structure using a dot-path."""
        if isinstance(data, RunConfig):
            data = data.model_dump(mode='json')

        keys = path.split('.')
        current = data

        try:
            for key in keys:
                if isinstance(current, dict):
                    current = current.get(key)
                elif isinstance(current, list) and key.isdigit():
                    current = current[int(key)]
                else:
                    return None

                if current is None:
                    return None
            return current
        except (IndexError, TypeError, AttributeError):
            return None

    def get_parameter(self, path: str) -> Any:
        """Returns the value of a parameter in the current live draft."""
        return self._get_nested_dict(self.live_config_dict, path)

    def check_continuation_mode(self) -> str:
        """
        Heuristically determines if current changes allow for 'resuming'
        or if they require a 'finetune' (fresh weights).
        """
        if not self._last_saved_config_dict or not self._draft_config:
            return "finetune"

        live_dict = self.live_config_dict
        for path in UNSAFE_RESUME_PARAMETERS:
            original_val = self._get_nested_dict(self._last_saved_config_dict, path)
            current_val = self._get_nested_dict(live_dict, path)
            if original_val != current_val:
                return "finetune"

        return "resume"

    # --- Loading & Saving ---

    def load_preset(self, preset_name: str) -> bool:
        """Loads a preset from disk and updates the application's 'last used' memory."""
        try:
            # 1. Load from ConfigManager (resolves inheritance)
            self._draft_config = self.config_manager.load_config(preset_name)
            self._last_saved_config_dict = self._draft_config.model_dump(mode='json')

            # 2. Update Internal State
            self.selected_preset = preset_name
            self.base_preset_name = preset_name
            self.checkpoint_path_for_continuation = None
            self.base_run_id_for_continuation = None
            self._changed_paths.clear()
            self.last_error = ""

            # PERSISTENCE FIX: Update the workspace setting immediately so V8 is remembered
            if not preset_name.startswith(("loaded_from", "continuation_of")):
                self.app_bus.workspace_service.ui_settings['last_selected_preset'] = preset_name

            # 3. Notify the UI to refresh all trees
            self.app_bus.post_message(ConfigChanged(is_full_refresh=True, source="system_load"))
            return True

        except Exception as e:
            self.last_error = f"Failed to load preset '{preset_name}': {escape(str(e))}"
            logger.error(self.last_error, exc_info=True)
            self._reset_state_on_error()
            return False

    def load_config_from_path(self, filepath: str) -> Tuple[bool, str]:
        """Loads a specific configuration file (e.g. from a past run output)."""
        try:
            self._draft_config = self.config_manager.load_config(filepath)
            self._last_saved_config_dict = self._draft_config.model_dump(mode='json')

            self.selected_preset = None
            # Extract run name from path for display purposes
            try:
                run_name = os.path.basename(os.path.dirname(filepath))
                self.base_preset_name = f"loaded_from_{run_name}"
            except:
                self.base_preset_name = "loaded_from_file"

            self.checkpoint_path_for_continuation = None
            self.base_run_id_for_continuation = None
            self._changed_paths.clear()
            self.last_error = ""

            self.app_bus.post_message(ConfigChanged(is_full_refresh=True, source="system_load"))
            return True, ""

        except Exception as e:
            error_msg = f"Failed to load config file: {escape(str(e))}"
            self.last_error = error_msg
            self._reset_state_on_error()
            return False, error_msg

    def prepare_run_for_continuation(self, checkpoint_path: str, base_run_id: str) -> Tuple[bool, str]:
        """Prepares the View Model to continue training from a specific checkpoint folder."""
        try:
            # Find the resolved config relative to the checkpoint directory
            run_dir = os.path.dirname(os.path.dirname(checkpoint_path))
            config_path = os.path.join(run_dir, "run_config_resolved.json")

            if not os.path.exists(config_path):
                config_path = os.path.join(checkpoint_path, "run_config_resolved.json")

            if not os.path.exists(config_path):
                 return False, "Could not find run_config_resolved.json in the run directory."

            success, msg = self.load_config_from_path(config_path)
            if not success:
                return False, msg

            self.checkpoint_path_for_continuation = checkpoint_path
            self.base_run_id_for_continuation = base_run_id
            self.base_preset_name = f"continuation_of_{base_run_id}"

            return True, ""
        except Exception as e:
            return False, str(e)

    def clear_continuation_state(self):
        """Exits the Fine-Tune lab state and reloads the last valid preset."""
        self.checkpoint_path_for_continuation = None
        self.base_run_id_for_continuation = None
        if self.selected_preset and not self.selected_preset.startswith("continuation_"):
            self.load_preset(self.selected_preset)
        else:
            self._reset_state_on_error()

    def _reset_state_on_error(self):
        self._draft_config = None
        self._last_saved_config_dict = None
        self.selected_preset = None
        self.base_preset_name = None
        self._changed_paths.clear()
        self.app_bus.post_message(ConfigChanged(is_full_refresh=True, source="system_error"))

    # --- Editing & Updates ---

    def update_parameter(self, path: str, new_value: Any, source: str = "user") -> bool:
        """
        Updates a parameter in the draft, re-validating it against the Pydantic schema.
        Handles nested path navigation and list indexing.
        """
        if not self._draft_config:
            self.last_error = "No configuration loaded."
            return False

        config_dict = self.live_config_dict
        try:
            keys = path.split('.')
            current = config_dict
            for key in keys[:-1]:
                if key.isdigit() and isinstance(current, list):
                    current = current[int(key)]
                elif isinstance(current, dict):
                    current = current.setdefault(key, {})
                else:
                    raise KeyError(f"Cannot traverse path {path} at {key}")

            last_key = keys[-1]
            if last_key.isdigit() and isinstance(current, list):
                current[int(last_key)] = new_value
            else:
                current[last_key] = new_value

            # Re-validate the entire dict against the Master Schema
            self._draft_config = RunConfig(**config_dict)

            # Update the staging area (change tracking)
            original_value = self._get_nested_dict(self._last_saved_config_dict, path)
            if new_value != original_value:
                self._changed_paths.add(path)
            else:
                self._changed_paths.discard(path)

            self.app_bus.post_message(ConfigChanged(is_full_refresh=False, source=source))
            return True

        except (ValidationError, Exception) as e:
            self.last_error = f"Invalid value for {path}: {e}"
            return False

    def reset_parameter_to_original(self, path: str) -> bool:
        """Reverts a staged change back to the original preset value."""
        if not self._last_saved_config_dict: return False
        original_value = self._get_nested_dict(self._last_saved_config_dict, path)
        return self.update_parameter(path, original_value, source="user_reset")

    def undo_last_change(self) -> Optional[str]:
        """Discards all staged changes in the draft."""
        if not self.is_dirty or not self._last_saved_config_dict:
            return None

        self._draft_config = RunConfig(**self._last_saved_config_dict)
        reverted_paths_count = len(self._changed_paths)
        self._changed_paths.clear()
        self.app_bus.post_message(ConfigChanged(is_full_refresh=True, source="user_undo"))
        return f"{reverted_paths_count} changes"

    # --- Helpers for UI Components ---

    def get_quick_parameters(self, ui_settings: Dict[str, Any]) -> Dict[str, Any]:
        """Constructs the data tree for the 'Run Setup' Quick Params view."""
        if not self._draft_config: return {}

        # These are the default high-impact RL parameters
        target_paths = [
            "training.num_episodes",
            "training.batch_size",
            "training.replay_buffer.size",
            "agent.hyperparameters.learning_rate",
            "agent.hyperparameters.gamma",
            "agent.hyperparameters.epsilon_start",
            "agent.hyperparameters.epsilon_decay_rate",
            "game_setup.grid_size"
        ]

        # Add user-defined favorites from UI settings
        target_paths.extend(ui_settings.get("quick_param_paths", []))
        target_paths = sorted(list(set(target_paths)))

        result = {}
        for path in target_paths:
            val = self.get_parameter(path)
            if val is not None:
                keys = path.split('.')
                curr = result
                for k in keys[:-1]:
                    curr = curr.setdefault(k, {})
                curr[keys[-1]] = val
        return result

    def get_available_algorithms(self) -> List[str]:
        return sorted(ALGORITHM_REGISTRY.get_registered_names())

    def get_available_rulesets(self) -> List[str]:
        rulesets = sorted(RULESET_REGISTRY.get_registered_names())
        from src.core.component_registry import ENV_REGISTRY
        if "rust_snake_v1" in ENV_REGISTRY.get_registered_names() and "rust_snake_v1" not in rulesets:
            rulesets.append("rust_snake_v1")
        return rulesets

    def get_available_grid_sizes(self) -> List[str]:
        return ["8x8", "10x10", "16x16", "32x32", "64x64", "Custom..."]

    def get_available_rules(self) -> List[str]:
        return sorted(RULE_REGISTRY.get_registered_names())

    def get_rule_schema(self, rule_name: str):
        try:
            rule_cls = RULE_REGISTRY.get(rule_name)
            if hasattr(rule_cls, 'get_config_schema'):
                return rule_cls.get_config_schema()
        except: pass
        return None

    def add_rule(self, rule_name: str, params: Dict[str, Any]):
        """Logic for adding rule modifiers (Pending dynamic rules implementation)."""
        self.app_bus.notify("Dynamic rules list requires schema update.", severity="warning")
        pass

    # --- Metadata & Preset Management ---

    def is_preset_default(self, preset_name: str) -> bool:
        """Checks if a preset is a protected System Definition."""
        details = self.metadata_manager.get_preset_details(preset_name)
        return details.get('is_default', 0) == 1 if details else False

    def get_current_tags(self) -> List[str]:
        return self._draft_config.metadata.tags if self._draft_config else []

    def generate_tags_from_config(self, config_dict: Dict[str, Any]) -> List[str]:
        """Auto-generates tags based on current hyperparameters/setup."""
        tags = set()
        grid = self._get_nested_dict(config_dict, "game_setup.grid_size")
        algo = self._get_nested_dict(config_dict, "agent.algorithm")
        if grid: tags.add(str(grid))
        if algo: tags.add(str(algo))
        return sorted(list(tags))

    def save_preset(self, preset_name: str, user_tags: Union[str, List[str]], as_default: bool = False) -> Tuple[bool, str]:
        """Persists the current draft to a YAML file and updates global memory."""
        if not self._draft_config: return False, "No config to save."

        if isinstance(user_tags, str):
            tags_list = [t.strip() for t in user_tags.split(',') if t.strip()]
        else:
            tags_list = user_tags
        self._draft_config.metadata.tags = tags_list

        # Determine target file path
        filename = f"{preset_name}.yaml"
        folder = "definitions" if as_default else "presets"
        game = self._draft_config.metadata.game_name
        agent_type = self._draft_config.agent.type

        save_path = self.config_manager.presets_root if not as_default else self.config_manager.definitions_root
        save_path = save_path / game / agent_type / filename

        try:
            os.makedirs(save_path.parent, exist_ok=True)
            with open(save_path, 'w', encoding='utf-8') as f:
                yaml.dump(self.live_config_dict, f, indent=2, sort_keys=False)

            self.metadata_manager.rescan_presets()
            self.selected_preset = preset_name
            self.base_preset_name = preset_name
            self._last_saved_config_dict = self.live_config_dict
            self._changed_paths.clear()

            # PERSISTENCE FIX: Update the workspace setting so this is remembered next time
            if not as_default:
                self.app_bus.workspace_service.ui_settings['last_selected_preset'] = preset_name

            return True, ""
        except Exception as e:
            return False, str(e)

    def overwrite_preset(self, preset_name: str) -> Tuple[bool, str]:
        return self.save_preset(preset_name, self.get_current_tags(), as_default=False)

    def delete_preset(self, preset_name: str) -> Tuple[bool, str]:
        return self.metadata_manager.delete_preset(preset_name)

    def rename_preset(self, old_name: str, new_name: str, tags: str) -> Tuple[bool, str]:
        # Implementation depends on the MetadataManager's update logic
        return self.metadata_manager.update_preset_metadata(old_name, new_name, "", [], False)
