# src/utils/dynamic_loader.py

import importlib.util
import sys
import os
import uuid
import inspect
from typing import Type, Any
import pathlib
import logging

from src.core.base_algorithm import BaseAlgorithm
from src.core.base_rule import BaseRule
from src.core.component_registry import ALGORITHM_REGISTRY, RULE_REGISTRY

logger = logging.getLogger(__name__)

class DynamicLoaderError(Exception):
    """Custom exception for dynamic loading errors."""
    pass

# Define the single trusted directory for dynamic code execution
_PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_TRUSTED_DYNAMIC_CODE_DIR = _PROJECT_ROOT / "workspace" / "toolsets"

def load_and_register_module_from_code(code_string: str, module_name: str, target_dir: str) -> None:
    """
    Loads a Python module from a string of code and registers any BaseAlgorithm
    or BaseRule classes found within it.

    Args:
        code_string: The Python code as a string.
        module_name: The name to assign to the dynamically loaded module.
        target_dir: The directory where the temporary file will be saved.

    Raises:
        DynamicLoaderError: If loading or registration fails.
    """
    # 1. CRITICAL SECURITY CHECK (Step 1.2)
    target_path = pathlib.Path(target_dir).resolve()
    trusted_path = _TRUSTED_DYNAMIC_CODE_DIR.resolve()

    # The target directory must be the precise trusted directory
    if target_path != trusted_path:
         logger.critical(f"SECURITY VIOLATION: Dynamic code loading is restricted to '{trusted_path}'. Attempted target: '{target_path}'.")
         raise DynamicLoaderError(f"Security error: Dynamic code loading not allowed outside of {trusted_path}")

    # Ensure the target directory exists
    os.makedirs(target_dir, exist_ok=True)

    # Create a temporary file for the module
    file_path = os.path.join(target_dir, f"{module_name}.py")
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(code_string)
    except IOError as e:
        raise DynamicLoaderError(f"Failed to write temporary module file {file_path}: {e}") from e

    # Add the target directory to sys.path to allow importlib to find it
    sys.path.insert(0, target_dir)

    try:
        spec = importlib.util.spec_from_file_location(module_name, file_path)
        if spec is None:
            raise DynamicLoaderError(f"Could not create module spec for {module_name} at {file_path}")
        module = importlib.util.module_from_spec(spec)
        # Add to sys.modules before exec_module to support relative imports
        sys.modules[module_name] = module
        spec.loader.exec_module(module)

        # Inspect the module for BaseAlgorithm or BaseRule subclasses and register them
        found_component = False
        for name, obj in inspect.getmembers(module):
            if inspect.isclass(obj):
                if issubclass(obj, BaseAlgorithm) and obj is not BaseAlgorithm:
                    ALGORITHM_REGISTRY.register(obj.get_name(), obj)
                    logger.info(f"Dynamically registered algorithm: {obj.get_name()}")
                    found_component = True
                elif issubclass(obj, BaseRule) and obj is not BaseRule:
                    RULE_REGISTRY.register(obj.get_name(), obj)
                    logger.info(f"Dynamically registered rule: {obj.get_name()}")
                    found_component = True

        if not found_component:
            raise DynamicLoaderError(f"No BaseAlgorithm or BaseRule subclass found in dynamically loaded module {module_name}.")

    except Exception as e:
        # Clean up the temporary file if loading fails
        if os.path.exists(file_path):
            os.remove(file_path)
        raise DynamicLoaderError(f"Error loading or registering dynamic module {module_name}: {e}") from e
    finally:
        # Remove the target directory from sys.path
        if target_dir in sys.path:
            sys.path.remove(target_dir)
