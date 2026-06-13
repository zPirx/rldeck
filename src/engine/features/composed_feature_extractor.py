# src/engine/features/composed_feature_extractor.py
import numpy as np
from typing import List, Dict, Any, Tuple, Union

from src.core.base_feature_extractor import BaseFeatureExtractor
from src.core.errors import FeatureExtractionError

# Canonical extractor ordering — ensures reproducible feature vectors
# regardless of YAML list order.
EXTRACTOR_ORDER = [
    "DangerSensor-v1",
    "FoodSensor-v1",
    "BodySensor-v1",
    "OpponentSensor-v1",
    "GridImage-v1",
    "AttentionInput-v1",
]


def _order_key(block: BaseFeatureExtractor) -> int:
    name = getattr(block, "_registry_name", type(block).__name__)
    try:
        return EXTRACTOR_ORDER.index(name)
    except ValueError:
        return 99


class ComposedFeatureExtractor:
    """
    Composes multiple feature extractor blocks into a single observation.

    - Enforces canonical extractor ordering (DangerSensor → FoodSensor → BodySensor …)
    - Supports pure-vector, pure-image, and hybrid (image + vector) pipelines
    - Provides group metadata for the attention network builder
    """

    def __init__(self, extractor_blocks: List[BaseFeatureExtractor]):
        if not extractor_blocks:
            raise FeatureExtractionError(
                "ComposedFeatureExtractor requires at least one extractor block."
            )
        # Sort into canonical order
        self.blocks = sorted(extractor_blocks, key=_order_key)
        self.env_params = self.blocks[0].env_params

        self.image_extractors  = [
            b for b in self.blocks
            if hasattr(b, "get_feature_shape") and len(b.get_feature_shape()) > 1
        ]
        self.vector_extractors = [
            b for b in self.blocks
            if not (hasattr(b, "get_feature_shape") and len(b.get_feature_shape()) > 1)
        ]
        self.is_hybrid = bool(self.image_extractors and self.vector_extractors)
        self._feature_shape = self._calculate_total_shape()

        # Build group metadata (used by the attention network builder)
        self._group_metadata: List[Dict[str, Any]] = []
        offset = 0
        for block in self.vector_extractors:
            size = block.get_feature_shape_delta()
            name = getattr(block, "_registry_name", type(block).__name__)
            self._group_metadata.append({
                "name":  name,
                "start": offset,
                "end":   offset + size,
                "size":  size,
            })
            offset += size

    def _calculate_total_shape(self) -> Union[Tuple[int, ...], Dict[str, Tuple[int, ...]]]:
        if self.is_hybrid:
            if len(self.image_extractors) > 1:
                raise FeatureExtractionError(
                    "Hybrid model supports only one image-based extractor."
                )
            image_shape  = self.image_extractors[0].get_feature_shape()
            vector_size  = sum(b.get_feature_shape_delta() for b in self.vector_extractors)
            return {"image_input": image_shape, "vector_input": (vector_size,)}
        elif self.image_extractors:
            return self.image_extractors[0].get_feature_shape()
        else:
            total = sum(b.get_feature_shape_delta() for b in self.vector_extractors)
            return (total,)

    def extract(
        self, raw_observation: Any, agent_idx: int
    ) -> Union[np.ndarray, Dict[str, np.ndarray]]:
        if isinstance(raw_observation, np.ndarray):
            return raw_observation
        try:
            if self.is_hybrid:
                image_features  = self.image_extractors[0].extract(raw_observation, agent_idx)
                vector_parts    = [b.extract(raw_observation, agent_idx) for b in self.vector_extractors]
                vector_features = np.concatenate(vector_parts, axis=0).astype(np.float32)
                return {
                    "image_input":  image_features.astype(np.float32),
                    "vector_input": vector_features,
                }
            elif self.image_extractors:
                return self.image_extractors[0].extract(raw_observation, agent_idx).astype(np.float32)
            else:
                parts = [b.extract(raw_observation, agent_idx) for b in self.vector_extractors]
                return np.concatenate(parts, axis=0).astype(np.float32)
        except Exception as e:
            raise FeatureExtractionError(
                f"Error during feature composition for agent {agent_idx}: {e}"
            ) from e

    def get_feature_shape(self) -> Union[Tuple[int, ...], Dict[str, Tuple[int, ...]]]:
        return self._feature_shape

    def get_feature_groups_metadata(self) -> List[Dict[str, Any]]:
        """Returns group boundaries for the attention network builder."""
        return self._group_metadata

    def get_config_dict(self) -> List[Dict[str, Any]]:
        return [block.config for block in self.blocks]
