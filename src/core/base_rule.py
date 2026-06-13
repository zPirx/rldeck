# src/core/base_rule.py

from abc import ABC, abstractmethod
from typing import List, Type, Any

from pydantic import BaseModel

class BaseRule(ABC):
    """
    Abstract Base Class for all game rule modules.

    This class defines the contract for a self-contained rule,
    encapsulating its configuration schema, application logic,
    and validation against other rules.
    """

    @staticmethod
    @abstractmethod
    def get_name() -> str:
        """
        Returns the unique string identifier for the rule.
        e.g., "food_spawner"
        """
        pass

    @staticmethod
    @abstractmethod
    def get_config_schema() -> Type[BaseModel]:
        """
        Returns the Pydantic model class for this rule's parameters.
        If the rule has no parameters, it should return an empty Pydantic model.
        """
        pass

    @abstractmethod
    def apply(self, environment: Any, config: BaseModel):
        """
        Applies the rule's logic to the given environment.

        Args:
            environment: The game environment instance to modify.
            config: A validated Pydantic model instance containing the
                    parameters for this rule.
        """
        pass

    def validate_with(self, other_rules: List['BaseRule']) -> List[str]:
        """
        Validates this rule against a list of other rules to check for
        conflicts or inconsistencies.

        Args:
            other_rules: A list of other rule instances that will be active.

        Returns:
            A list of warning messages. An empty list means no conflicts.
        """
        return []
