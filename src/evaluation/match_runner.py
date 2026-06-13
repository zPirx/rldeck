# src/evaluation/match_runner.py
import time
import numpy as np
from typing import List, Dict, Any, Optional, Generator, Union
from dataclasses import dataclass

from src.core.base_env import BaseEnvironment
from src.core.base_player import BasePlayer

@dataclass
class MatchUpdate:
    """Event yielded during a match execution."""
    type: str  # 'frame', 'result', 'log'
    payload: Any

class MatchRunner:
    """
    Executes a series of games between players in a given environment.
    Decoupled from any UI code. Yields updates for the caller to handle.
    """
    def __init__(self, environment: BaseEnvironment, players: List[BasePlayer]):
        self.env = environment
        self.players = players
        self.num_agents = len(players)

    def run_series(self, num_games: int, max_steps: int = 2000, base_seed: Optional[int] = None, human_start_dir: str = "RIGHT") -> Generator[MatchUpdate, None, Dict[str, Any]]:
        """
        Runs a set number of games.
        Yields MatchUpdate objects (frames for rendering, logs).
        Returns aggregate stats.
        """
        wins = [0] * self.num_agents
        draws = 0

        for game_num in range(1, num_games + 1):
            yield MatchUpdate("log", f"\n--- Starting Game {game_num}/{num_games} ---")

            # Reset
            from src.engine.rulesets.snake.constants import Direction
            dir_map = {"UP": Direction.UP, "DOWN": Direction.DOWN, "LEFT": Direction.LEFT, "RIGHT": Direction.RIGHT}
            human_dirs = {}
            for i, p in enumerate(self.players):
                if getattr(p, "is_human", False):
                    human_dirs[i] = dir_map.get(human_start_dir, Direction.RIGHT)
            if hasattr(self.env, "ruleset"):
                self.env.ruleset.human_start_dirs = human_dirs

            seed = base_seed + game_num if base_seed is not None else None
            raw_obs_list, info = self.env.reset(seed=seed)
            terminated = False
            steps = 0
            frames = []

            # Game Loop
            while not terminated and steps < max_steps:
                # 1. Render State (Standardized state dict)
                render_state = self.env.ruleset.get_render_state()
                for i, s_data in enumerate(render_state.get("snakes_data",[])):
                    if i < len(self.players):
                        s_data["is_human"] = getattr(self.players[i], "is_human", False)
                render_state["grid_size"] = (self.env.grid_w, self.env.grid_h) # Ensure grid size is passed
                yield MatchUpdate("frame", render_state)

                # 2. Get Actions
                actions = []
                for i, p in enumerate(self.players):
                    obs = raw_obs_list[i] if self.num_agents > 1 else raw_obs_list[0]
                    action = p.get_action(obs)
                    actions.append(action)

                # 3. Step Environment
                raw_obs_list, _, term_dict, _, info = self.env.step(actions)
                terminated = term_dict.get("__all__", False)
                steps += 1

            # Game Over Logic
            final_info = info.get("__all__", {})
            winner_val = final_info.get("winner", -1)

            result_data = {
                "game": game_num,
                "steps": steps,
                "winner_val": winner_val,
                "scores": [info.get(i, {}).get("score", 0) for i in range(self.num_agents)]
            }

            # Update Stats
            if self.num_agents > 1:
                if winner_val == 0: wins[0] += 1
                elif winner_val == 1: wins[1] += 1
                else: draws += 1

            yield MatchUpdate("result", result_data)

        # Final Report
        yield MatchUpdate("log", "\n[bold green]Match Series Finished![/bold green]")
        if self.num_agents > 1:
            yield MatchUpdate("log", f"Overall: P1 Wins: {wins[0]}, P2 Wins: {wins[1]}, Draws: {draws}")

        return {"wins": wins, "draws": draws}
