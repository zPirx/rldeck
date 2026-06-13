# src/players/random_player.py

import random
from typing import Any, Optional, Dict, List
from src.core.base_player import BasePlayer

class RandomPlayer(BasePlayer):
    def __init__(self,
                 player_id: Any,
                 action_space_for_player: Any, # e.g., gymnasium.spaces.Discrete
                 config: Optional[Dict[str, Any]] = None):
        super().__init__(player_id, config)
        self.action_space = action_space_for_player

        if not (hasattr(self.action_space, 'sample') or hasattr(self.action_space, 'n')):
            raise TypeError(
                "RandomPlayer requires an action_space with a .sample() method or a .n attribute."
            )

    def get_action(self, observation: Any, legal_actions: Optional[List[Any]] = None) -> Any:
        if legal_actions is not None and len(legal_actions) > 0:
            # If a list of legal actions is provided, sample from it
            return random.choice(legal_actions)
        elif hasattr(self.action_space, 'sample'):
            # If the action space has a sample method (like Gymnasium spaces)
            # and no specific legal_actions were given or they were empty, use it.
            # Masked sampling would be ideal here if action_space supports it and legal_actions were a mask.
            return self.action_space.sample()
        elif hasattr(self.action_space, 'n'):
            # Fallback for simple discrete spaces if no legal_actions given
            return random.randrange(self.action_space.n)
        else:
            # This case should be caught by the __init__ check, but as a safeguard:
            raise RuntimeError(
                "RandomPlayer cannot determine how to sample an action from the provided action_space."
            )
