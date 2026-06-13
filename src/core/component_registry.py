# src/core/component_registry.py

from typing import Type, Dict, Any, Optional, List, Tuple

from src.core.errors import ConfigError

class Registry:
    """A generic registry for mapping string identifiers to classes and their properties."""
    def __init__(self, name: str):
        self._name = name
        self._registry: Dict[str, Tuple[Type[Any], Dict[str, Any]]] = {}

    def register(self, name: str, component_class: Type[Any], properties: Optional[Dict[str, Any]] = None) -> None:
        """Registers a component with an optional properties dictionary."""
        if name in self._registry:
            raise KeyError(f"{self._name} Registry Error: '{name}' is already registered.")
        self._registry[name] = (component_class, properties or {})

    def get(self, name: str) -> Type[Any]:
        """Retrieves the registered component class by name."""
        component_tuple = self._registry.get(name)
        if component_tuple is None:
            available = ", ".join(self._registry.keys())
            raise ConfigError(
                f"{self._name} with ID '{name}' not found. "
                f"Available {self._name}s: [{available}]"
            )
        return component_tuple[0]

    def get_properties(self, name: str) -> Optional[Dict[str, Any]]:
        """Retrieves the properties dictionary for a registered component."""
        component_tuple = self._registry.get(name)
        return component_tuple[1] if component_tuple else None

    def get_registered_names(self) -> List[str]:
        return list(self._registry.keys())

# --- Global Singleton Instances ---
ENV_REGISTRY = Registry("Environment")
AGENT_REGISTRY = Registry("Agent")
ALGORITHM_REGISTRY = Registry("Algorithm")
RULE_REGISTRY = Registry("Rule")
RULESET_REGISTRY = Registry("RuleSet")
FEATURE_EXTRACTOR_REGISTRY = Registry("FeatureExtractorBlock")
MODEL_REGISTRY = Registry("Model")
