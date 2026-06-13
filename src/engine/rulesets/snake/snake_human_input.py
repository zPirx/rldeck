# src/engine/rulesets/snake/snake_human_input.py

from typing import Any, Dict, Optional, List, Union

try:
    from textual import events as textual_events
    TEXTUAL_AVAILABLE = True
except ImportError:
    textual_events = None
    TEXTUAL_AVAILABLE = False

from .constants import Direction

def map_key_events_to_snake_actions(
    key_events: List[Any],
    raw_observation_for_player: Dict[str, Any]
) -> Optional[Union[int, str]]:
    """Maps Textual key events to Snake game actions (0: straight, 1: right, 2: left)."""
    current_snake_direction = raw_observation_for_player.get("my_direction")
    if current_snake_direction is None:
        return None

    for event in key_events:
        # Check if it's a Textual key event
        if TEXTUAL_AVAILABLE and isinstance(event, textual_events.Key):
            key = event.key
            if key == "left":
                if current_snake_direction == Direction.UP: return 2
                elif current_snake_direction == Direction.DOWN: return 1
            elif key == "right":
                if current_snake_direction == Direction.UP: return 1
                elif current_snake_direction == Direction.DOWN: return 2
            elif key == "up":
                if current_snake_direction == Direction.LEFT: return 1
                elif current_snake_direction == Direction.RIGHT: return 2
            elif key == "down":
                if current_snake_direction == Direction.LEFT: return 2
                elif current_snake_direction == Direction.RIGHT: return 1
    return None

def get_snake_human_input_action_map_pygame() -> Dict[int, Any]:
    """
    Returns a dictionary mapping Pygame key constants to abstract actions.
    This is used by the renderer for direct input handling.
    """
    try:
        import pygame
        return {
            pygame.K_LEFT: 'TURN_LEFT_ABSOLUTE_KEY',
            pygame.K_RIGHT: 'TURN_RIGHT_ABSOLUTE_KEY',
            pygame.K_UP: 'TURN_UP_ABSOLUTE_KEY',
            pygame.K_DOWN: 'TURN_DOWN_ABSOLUTE_KEY',
        }
    except ImportError:
        return {}
