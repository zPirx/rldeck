# src/engine/features/scaling_wrapper_extractor.py
"""
DEPRECATED — FeatureScalingWrapper-v1 has been removed.

Feature scaling via manual weights was an anti-pattern:
  - It mutated features before they entered the replay buffer,
    making buffer contents invalid if weights were changed.
  - The correct location for any scaling is inside the network graph
    (e.g. LayerNormalization) or left to the Adam optimizer.

Presets that used FeatureScalingWrapper-v1 have been migrated to flat
perception lists. This file is kept to avoid import errors during the
transition but registers nothing.
"""
# No registration. FeatureScalingWrapper-v1 is no longer a valid extractor.
