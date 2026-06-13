# src/models/model_factory.py
import tensorflow as tf
from typing import Dict, Any, Callable, Optional, Tuple, List
import logging

from src.core.component_registry import MODEL_REGISTRY

logger = logging.getLogger(__name__)


class ModelFactory:
    """
    Factory class for creating neural network models.
    """

    def __init__(self):
        """Initialize the model factory."""
        self.registry = MODEL_REGISTRY

    def get_architecture_properties(self, builder: str) -> Optional[Dict[str, Any]]:
        return self.registry.get_properties(builder)

    def create_model(
        self,
        builder: str,
        state_shape: Tuple[int, ...],
        output_spec: Dict[str, Any],
        architecture_config: Dict[str, Any]
    ) -> Tuple[tf.keras.Model, List[tf.keras.layers.Layer], List[tf.Variable], List[tf.Variable]]:
        """
        Create a model using a registered builder.

        """
        builder_func = self.registry.get(builder)

        if builder_func is None:
            available = ", ".join(self.registry.get_registered_names())
            raise ValueError(
                f"Model architecture '{builder}' not found in registry. "
                f"Available architectures: {available}"
            )

        try:

            model, special_layers, main_vars, attention_vars = builder_func(state_shape, output_spec, architecture_config)

            logger.info(
                f"Created model '{builder}' with input shape {state_shape} "
                f"and {model.count_params()} parameters"
            )

            return model, special_layers, main_vars, attention_vars

        except Exception as e:
            logger.error(f"Failed to create model '{builder}': {e}", exc_info=True)
            raise

    def create_model_with_feature_metadata(
        self,
        builder: str,
        state_shape: Tuple[int, ...],
        output_spec: Dict[str, Any],
        architecture_config: Dict[str, Any],
        feature_extractors: List[Any]
    ) -> Tuple[tf.keras.Model, List[tf.keras.layers.Layer], List[tf.Variable], List[tf.Variable]]:
        """
        Enhanced model creation that passes feature group metadata to the model.

        """

        feature_groups = []
        for extractor in feature_extractors:
            # Check for the specific method that returns the metadata needed for attention.
            if hasattr(extractor, 'get_feature_groups_metadata'):
                groups = extractor.get_feature_groups_metadata()
                if groups: feature_groups.extend(groups)

        if feature_groups:
            # Inject the feature group metadata into the model's architecture config.
            enhanced_config = {**architecture_config, "feature_groups": feature_groups}
            logger.info(
                f"Creating model with {len(feature_groups)} feature groups: "
                f"{[g['name'] for g in feature_groups]}"
            )
            return self.create_model(builder, state_shape, output_spec, enhanced_config)
        else:
            # If no metadata is found, create the model normally.
            return self.create_model(builder, state_shape, output_spec, architecture_config)
