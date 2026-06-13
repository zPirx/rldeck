# src/utils/conflict_evaluator.py
"""
Shared conflict evaluator.

Reads conflict rules from data/conflict_rules.json and evaluates them
against a parsed RunConfig dict. Used by:
  - training_manager.start_run() to snapshot conflicts when a run starts
  - autopilot tools that want to inspect a config before launching
  - the frontend (indirectly, via the regenerated TypeScript rules)

Computes derived signals (e.g. has_image_perception) on the fly because
some conditions can't be expressed as a simple dot-path lookup.
"""

from __future__ import annotations
import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_RULES_PATH = _PROJECT_ROOT / "data" / "conflict_rules.json"


def _load_rules() -> list[dict]:
    if not _RULES_PATH.exists():
        return []
    try:
        with open(_RULES_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        rules = data.get("rules", [])
        if not isinstance(rules, list):
            logger.warning("conflict_rules.json: 'rules' is not a list")
            return []
        return rules
    except Exception as e:
        logger.warning("Failed to load conflict_rules.json: %s", e)
        return []


def _compute_derived(config: dict) -> dict:
    """Compute fields under _derived.* that rules can reference."""
    derived: dict[str, Any] = {}

    # has_image_perception
    has_image = False
    perception = (config.get("agent") or {}).get("perception", []) or []
    for p in perception:
        if not isinstance(p, dict):
            continue
        t = p.get("type", "")
        if "GridAsImage" in t:
            has_image = True
            break
        if t == "FeatureScalingWrapper-v1":
            inner = (p.get("params", {}) or {}).get("extractors", [])
            for ext in inner:
                if isinstance(ext, dict) and "GridAsImage" in ext.get("type", ""):
                    has_image = True
                    break
    derived["has_image_perception"] = has_image

    # has_attention_network
    has_attention = False
    for _name, arch in (config.get("networks") or {}).items():
        if not isinstance(arch, dict):
            continue
        if arch.get("builder") == "attention":
            has_attention = True
            break
        if "attention_block_config" in arch:
            has_attention = True
            break
    derived["has_attention_network"] = has_attention

    # distance_shaping_active
    rs = (config.get("game_setup") or {}).get("ruleset_settings", {}) or {}
    closer  = float(rs.get("reward_closer", 0) or 0)
    further = float(rs.get("reward_further", 0) or 0)
    derived["distance_shaping_active"] = (closer != 0.0 or further != 0.0)

    return derived


def _get_path(obj: Any, dot_path: str, default=None):
    cur = obj
    for key in dot_path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(key)
        else:
            return default
        if cur is None:
            return default
    return cur


def _check_condition(condition: dict, config: dict, derived: dict) -> bool:
    path  = condition.get("path", "")
    op    = condition.get("op", "eq")
    value = condition.get("value")

    if path.startswith("_derived."):
        actual = derived.get(path[len("_derived."):])
    else:
        actual = _get_path(config, path)

    try:
        if op == "eq":      return actual == value
        if op == "ne":      return actual != value
        if op == "gt":      return actual is not None and actual > value
        if op == "gte":     return actual is not None and actual >= value
        if op == "lt":      return actual is not None and actual < value
        if op == "lte":     return actual is not None and actual <= value
        if op == "in":      return actual in (value or [])
        if op == "not_in":  return actual not in (value or [])
        if op == "truthy":  return bool(actual)
        if op == "falsy":   return not bool(actual)
    except Exception:
        return False
    return False


def _rule_fires(rule: dict, config: dict, derived: dict) -> bool:
    conditions = rule.get("when", [])
    if not isinstance(conditions, list) or not conditions:
        return False
    # level=0 means rule is disabled
    if int(rule.get("level", 2)) == 0:
        return False
    return all(_check_condition(c, config, derived) for c in conditions)


def evaluate_conflicts(config: dict) -> list[dict]:
    """
    Return the list of conflicts fired by this config.

    Each conflict dict has: level, rule, title, reason.
    Returns [] if no rules fire or rules file is missing.
    """
    rules = _load_rules()
    if not rules:
        return []
    derived = _compute_derived(config)
    fired: list[dict] = []
    for rule in rules:
        try:
            if _rule_fires(rule, config, derived):
                fired.append({
                    "level":  int(rule.get("level", 2)),
                    "rule":   rule.get("id", "unknown"),
                    "title":  rule.get("title", ""),
                    "reason": rule.get("reason", ""),
                })
        except Exception as e:
            logger.warning("Rule %s evaluation failed: %s", rule.get("id"), e)
    return fired


def summarize_conflicts(conflicts: list[dict]) -> str:
    if not conflicts:
        return ""
    levels = sorted({int(c.get("level", 0)) for c in conflicts})
    if 1 in levels:
        return "+".join(f"L{l}" for l in levels)
    parts = [f"L{l}" for l in levels if l in (2, 3)]
    return "+".join(parts) if parts else ""
