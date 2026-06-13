# src/players/human_player.py

import collections
from typing import Any, Optional, Dict, Callable, List
from src.core.base_player import BasePlayer

# Import Textual key event for type hinting
try:
    from textual import events
except ImportError:
    events = None

class HumanPlayer(BasePlayer):
    def __init__(self,
                 player_id: Any,
                 game_name: str, # For game-specific default actions
                 input_event_queue: collections.deque,
                 action_mapper_func: Callable[[List[Any], Dict[str,Any]], Optional[Any]],
                 config: Optional[Dict[str, Any]] = None):
        super().__init__(player_id, config)
        self.game_name = game_name.lower() # Normalize for easier comparison
        self.input_event_queue = input_event_queue
        self.action_mapper_func = action_mapper_func
        self._last_processed_event_ids: set = set()

    def get_action(self, raw_observation_for_player: Any, legal_actions: Optional[Any] = None) -> Any:
        events_this_tick: List[Any] = []
        try:
            # Process all keys pressed since the last game tick
            while True:
                events_this_tick.append(self.input_event_queue.popleft())
        except IndexError:
            pass # Queue is empty

        # If textual is available, filter for key events
        if events:
             key_events = [e for e in events_this_tick if isinstance(e, events.Key)]
             if key_events:
                 # Pass the most recent key press to the mapper
                 action = self.action_mapper_func([key_events[-1]], raw_observation_for_player)
                 if action is not None:
                     return action

        # Default action if no relevant key was pressed
        if self.game_name == "snake":
            return 0 # 0 typically means "go straight" for Snake
        return None

    @property
    def is_human(self) -> bool:
        return True
