# src/evaluation/arena_runner.py

import time
import numpy as np
from typing import Any, Dict, List, Optional, Tuple

from src.core.base_env import BaseEnvironment
from src.core.base_player import BasePlayer
from src.core.base_game_renderer import BaseGameRenderer

class ArenaRunner:
    def __init__(self,
                 environment: BaseEnvironment,
                 players: List[BasePlayer],
                 num_games: int,
                 render_fps: int = 15,
                 renderer: Optional[BaseGameRenderer] = None,
                 video_capture_params: Optional[Dict[str, Any]] = None):
        if len(players) != environment.num_agents:
            raise ValueError(f"Number of players ({len(players)}) must match environment's num_agents ({environment.num_agents}).")

        self.environment = environment
        self.players = players
        self.num_games = num_games
        self.render_fps = render_fps
        self.renderer = renderer
        self.video_capture_params = video_capture_params or {}

        # Initialize per-player stats
        self.player_wins = [0] * len(players)
        self.draws = 0
        self.total_scores = [0.0] * len(players)
        self.max_scores = [-float('inf')] * len(players)

    def run(self) -> Dict[str, Any]:
        print(f"[ArenaRunner] Starting arena for {self.num_games} games...")
        sleep_duration = 1.0 / self.render_fps if self.renderer and self.render_fps > 0 else 0

        for game_num in range(1, self.num_games + 1):
            print(f"  --- Starting Game {game_num}/{self.num_games} ---", flush=True)
            raw_obs_package, info = self.environment.reset()

            terminated = False; truncated = False
            steps = 0

            while not (terminated or truncated):
                if self.renderer:
                    human_input_action = self.renderer.handle_input()
                    if human_input_action == "QUIT_GAME_SIGNAL":
                        print("[ArenaRunner] Quit signal received from renderer. Ending arena.", flush=True)
                        self.environment.close()
                        return self._get_final_results()

                actions: List[Any] = []
                for i, player in enumerate(self.players):
                    obs_for_player = raw_obs_package[i] if self.environment.num_agents > 1 else raw_obs_package
                    action = player.get_action(obs_for_player)
                    if action == "QUIT_GAME_SIGNAL":
                        print("[ArenaRunner] Quit signal received from player. Ending arena.", flush=True)
                        self.environment.close()
                        return self._get_final_results()
                    actions.append(action)

                env_action = actions if self.environment.num_agents > 1 else actions[0]

                next_raw_obs_package, rewards, terminated_pkg, truncated_pkg, info_pkg = self.environment.step(env_action)
                raw_obs_package = next_raw_obs_package
                steps += 1

                terminated = terminated_pkg.get("__all__", False) if isinstance(terminated_pkg, dict) else terminated_pkg
                truncated = truncated_pkg.get("__all__", False) if isinstance(truncated_pkg, dict) else truncated_pkg

                if self.renderer:
                    self.renderer.render_frame(mode='human')
                    if sleep_duration > 0: time.sleep(sleep_duration)

            # --- Post-Game Stats Update ---
            self._update_stats_from_info(info_pkg)
            winner = info_pkg.get("__all__", {}).get("winner", -1)
            final_scores = [info_pkg.get(i, {}).get("score", 0) for i in range(self.environment.num_agents)]
            print(f"  Game {game_num} finished in {steps} steps. Winner: {winner}, Final Scores: {final_scores}", flush=True)


        print("[ArenaRunner] All games finished.", flush=True)
        self.environment.close()
        return self._get_final_results()

    def _update_stats_from_info(self, info_pkg: Dict[str, Any]):
        # This assumes a certain structure for info_pkg, typical for MARL envs
        # For single agent env, info_pkg itself might be the single info dict.
        winner = info_pkg.get("__all__", {}).get("winner", -1)
        if winner == -1: # No decisive winner, check scores
             scores = [info_pkg.get(i, {}).get("score", 0) for i in range(self.environment.num_agents)]
             if len(scores) > 1 and scores[0] == scores[1]: self.draws += 1
             elif len(scores) > 1 and scores[0] > scores[1]: self.player_wins[0] += 1
             elif len(scores) > 1 and scores[1] > scores[0]: self.player_wins[1] += 1
             elif len(scores) == 1: pass # Single player game ended, no win/loss/draw
        elif winner >= 0 and winner < len(self.player_wins):
            self.player_wins[winner] += 1
        else: # Draw
            self.draws += 1

        for i in range(self.environment.num_agents):
            player_info = info_pkg.get(i) if self.environment.num_agents > 1 else info_pkg
            if player_info:
                score = player_info.get("score", 0)
                self.total_scores[i] += score
                if score > self.max_scores[i]:
                    self.max_scores[i] = score

    def _get_final_results(self) -> Dict[str, Any]:
        results: Dict[str, Any] = {
            "games_played": sum(self.player_wins) + self.draws,
            "draws": self.draws,
            "player_stats": []
        }
        for i in range(len(self.players)):
            games_played = results["games_played"]
            avg_score = self.total_scores[i] / games_played if games_played > 0 else 0
            win_rate = (self.player_wins[i] / games_played) * 100 if games_played > 0 else 0
            player_stat = {
                "player_id": self.players[i].player_id,
                "player_class": self.players[i].__class__.__name__,
                "wins": self.player_wins[i],
                "win_rate_percent": round(win_rate, 2),
                "average_score": round(avg_score, 2),
                "max_score": self.max_scores[i] if self.max_scores[i] > -float('inf') else 0
            }
            results["player_stats"].append(player_stat)
        return results
