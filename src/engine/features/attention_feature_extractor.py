# src/engine/features/attention_feature_extractor.py
"""
AttentionInput-v1 — thin wrapper that tags inner extractors with group metadata
so ComposedFeatureExtractor can pass structured boundaries to the attention builder.

Scaling weights have been removed. Feature normalization is the network's job
(LayerNorm or the Adam optimizer), not the extractor's.
"""
import numpy as np
from typing import Dict, Any, List
from src.core.base_feature_extractor import BaseFeatureExtractor
from src.core.component_registry import FEATURE_EXTRACTOR_REGISTRY

# Canonical ordering shared with ComposedFeatureExtractor
_ORDER = ["DangerSensor-v1", "FoodSensor-v1", "BodySensor-v1", "OpponentSensor-v1"]


class AttentionInputExtractor(BaseFeatureExtractor):
    """
    Composes inner extractors and exposes group metadata for the attention layer.
    Used when builder=attention in the networks block.

    The inner extractors are listed directly under the AttentionInput-v1 entry:

      perception:
        - type: AttentionInput-v1
          params:
            extractors:
              - type: DangerSensor-v1
                params: {}
              - type: FoodSensor-v1
                params: {}
              - type: BodySensor-v1
                params: {}
    """

    def __init__(self, env_params: Dict, ruleset_params: Dict, config: Dict):
        super().__init__(env_params, ruleset_params, config)
        self.params = self.config.get("params", {})

        self.extractors: List[Dict[str, Any]] = []
        current_idx = 0

        raw_configs = sorted(
            self.params.get("extractors", []),
            key=lambda x: _ORDER.index(x.get("type")) if x.get("type") in _ORDER else 99,
        )

        for ext_cfg in raw_configs:
            ext_type   = ext_cfg.get("type")
            ext_params = ext_cfg.get("params", {})
            cls = FEATURE_EXTRACTOR_REGISTRY.get(ext_type)
            if not cls:
                continue
            extractor    = cls(env_params, ruleset_params, {"params": ext_params})
            feature_size = extractor.get_feature_shape_delta()
            self.extractors.append({
                "type":      ext_type,
                "extractor": extractor,
                "start":     current_idx,
                "end":       current_idx + feature_size,
                "size":      feature_size,
            })
            current_idx += feature_size

        self._feature_size = current_idx

    def get_feature_shape_delta(self) -> int:
        return self._feature_size

    def get_feature_groups_metadata(self) -> List[Dict[str, Any]]:
        return [
            {"name": e["type"], "start": e["start"], "end": e["end"], "size": e["size"]}
            for e in self.extractors
        ]

    def extract(self, obs: Dict[str, Any], agent_idx: int) -> np.ndarray:
        parts = [e["extractor"].extract(obs, agent_idx) for e in self.extractors]
        return np.concatenate(parts) if parts else np.array([], dtype=np.float32)


FEATURE_EXTRACTOR_REGISTRY.register("AttentionInput-v1", AttentionInputExtractor)
