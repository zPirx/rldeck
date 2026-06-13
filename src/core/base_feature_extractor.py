# src/core/base_feature_extractor.py

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple, List

import numpy as np

class BaseFeatureExtractor(ABC):
    """
    Abstract Base Class for feature extractor blocks.

    A feature extractor block's role is to convert a raw observation from an
    environment's ruleset into a numerical feature vector (a numpy array).
    Multiple blocks can be composed to create a final, comprehensive feature set.
    """
    def __init__(self,
                 env_params: Dict[str, Any],
                 ruleset_params: Dict[str, Any],
                 config: Optional[Dict[str, Any]] = None
                ):
        """
        Initializes the feature extractor block.

        Args:
            env_params: A dictionary of parameters from the environment engine's
                        configuration (e.g., grid_w, grid_h).
            ruleset_params: A dictionary of parameters from the active ruleset's
                            configuration (e.g., reward_food).
            config: A dictionary containing the specific configuration for this
                    feature block (e.g., which sub-features to enable/disable).
        """
        self.env_params = env_params
        self.ruleset_params = ruleset_params
        self.config = config if config is not None else {}

    @abstractmethod
    def extract(self, raw_observation: Dict[str, Any], agent_idx: int) -> np.ndarray:
        """
        Transforms a raw observation from the ruleset into a feature vector.

        Args:
            raw_observation: The raw observation dictionary from the
                             ruleset's get_observations() method.
            agent_idx: The index of the agent for whom the features are being
                       extracted. This is crucial for multi-agent environments.

        Returns:
            A numpy array representing the calculated features for this block.
        """
        pass

    @abstractmethod
    def get_feature_shape_delta(self) -> int:
        """
        Returns the number of features this block adds to the feature vector.
        This is used by the composed extractor to calculate the total shape.

        Returns:
            An integer representing the size of this block's feature vector.
        """
        pass
