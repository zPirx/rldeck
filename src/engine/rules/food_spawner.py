# src/engine/rules/food_spawner.py

from typing import Type, List
from pydantic import BaseModel, Field

from src.core.base_rule import BaseRule
from src.core.component_registry import RULE_REGISTRY

class FoodSpawnerConfig(BaseModel):
    """Configuration for the FoodSpawnerRule."""
    reward_food: float = Field(10.0, description="Reward for eating food.")
    
class FoodSpawnerRule(BaseRule):
    """
    A simple rule that handles basic food spawning and consumption.
    This rule can be extended to handle multiple food types, decay, etc.
    """
    @staticmethod
    def get_name() -> str:
        return "food_spawner"

    @staticmethod
    def get_config_schema() -> Type[BaseModel]:
        return FoodSpawnerConfig

    def apply(self, environment: any, config: FoodSpawnerConfig):
        """
        Modifies the environment to include food spawning logic.
        """
        # We can attach the config to the environment for later use
        # in the environment's step or reset methods.
        if not hasattr(environment, 'rule_configs'):
            environment.rule_configs = {}
        environment.rule_configs['food_spawner'] = config

    def validate_with(self, other_rules: List[BaseRule]) -> List[str]:
        """
        Validates that no other rule is trying to control food spawning.
        """
        warnings = []
        for rule in other_rules:
            if rule.get_name() == "food_spawner":
                warnings.append("Conflict: Multiple 'food_spawner' rules are active. Only one should be used.")
        return warnings

# Register the rule
RULE_REGISTRY.register(FoodSpawnerRule.get_name(), FoodSpawnerRule)
