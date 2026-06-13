# apps/tui/services/arena_service.py

import os
import traceback
import asyncio
from typing import Dict, Any, Optional, List, Tuple
from collections import deque
import numpy as np

from textual.app import App
from textual.worker import get_current_worker
from textual import events

from src.engine.environments.grid_world.grid_world_env import GridWorldEnv
from src.core.base_player import BasePlayer
from src.players.ai_player import AIPlayer
from src.players.human_player import HumanPlayer
from src.players.random_player import RandomPlayer
from src.players.lookahead_player import LookaheadPlayer
from src.engine.rulesets.snake.snake_renderer import PygameSnakeRenderer
from src.engine.rulesets.snake.snake_human_input import map_key_events_to_snake_actions
from apps.tui.ui.messages import ArenaLog, ArenaResult, ArenaFrameUpdate
from src.utils.agent_loader import load_agent_package
from src.evaluation.match_runner import MatchRunner, MatchUpdate

class ArenaServiceError(Exception):
    pass

class ArenaService:
    def __init__(self, app: App):
        self.app = app
        self.match_in_progress = False
        self.last_completed_game_frames: List[np.ndarray] =[]

    async def run_match(self, **match_params):
        if self.match_in_progress:
            self.app.post_message(ArenaLog("[bold red]ERROR: A match is already in progress.[/bold red]"))
            return

        self.match_in_progress = True
        self.last_completed_game_frames.clear()
        worker = get_current_worker()
        renderer: Optional[PygameSnakeRenderer] = None

        def log(msg: str):
            if not worker.is_cancelled:
                self.app.post_message(ArenaLog(msg))

        try:
            players = match_params["players"]
            num_agents = len(players)
            grid_size = match_params["grid_size"]
            fps = match_params.get("fps", 30.0)
            sleep_duration = 1.0 / fps if fps > 0 else 0

            log(f"[cyan]Setting up {grid_size[0]}x{grid_size[1]} match ({num_agents}-player) at {fps} FPS...[/cyan]")

            # 1. Setup Environment
            env_config = {"grid_w": grid_size[0], "grid_h": grid_size[1], "num_agents": num_agents}
            ruleset_config = {"ruleset_id": "snake_v1"}
            environment = GridWorldEnv(env_config, ruleset_config,[])

            # 2. Setup Renderer (for image output)
            renderer_config = {
                "grid_w": grid_size[0], "grid_h": grid_size[1], "is_marl": num_agents > 1,
                "block_size": 16, "style_name": match_params["style_name"],
                "pulse_effect_name": match_params["pulse_effect"],
                "particle_effect_name": match_params["particle_effect"]
            }
            res_str = match_params.get("resolution", "Auto")
            if res_str != "Auto" and 'x' in res_str:
                try:
                    w, _ = map(int, res_str.split('x'))
                    renderer_config["block_size"] = max(1, w // grid_size[0])
                except: pass

            renderer = PygameSnakeRenderer(environment, renderer_config)
            if renderer: renderer.reset_per_game()

            # 3. Setup Players
            log("[cyan]Instantiating players...[/cyan]")
            players: List[BasePlayer] =[]
            for i, p_config in enumerate(players):
                player_type = p_config.get('type')

                if player_type in['ai', 'lookahead']:
                    agent_path = p_config.get('agent_path')
                    if not agent_path: raise ArenaServiceError(f"Player {i+1} has no agent path.")
                    loaded_agents, feature_extractors, _ = load_agent_package(
                        agent_path, self.app.model_factory,
                        self.app.env_registry, self.app.feature_extractor_registry, self.app.algorithm_registry
                    )

                    depth = match_params.get("lookahead_depth", 3)
                    eval_eps = match_params.get("eval_epsilon", 0.0)

                    if player_type == 'ai':
                        player_instance = AIPlayer(player_id=i, agent=loaded_agents[0], feature_extractor=feature_extractors[0])
                        if eval_eps > 0:
                            player_instance.set_train_mode(True)
                            if hasattr(player_instance.agent, 'action_strategy') and hasattr(player_instance.agent.action_strategy, 'epsilon'):
                                player_instance.agent.action_strategy.epsilon = eval_eps
                        else:
                            player_instance.set_train_mode(False)
                    else:
                        # Instantiate the Batched Lookahead Wrapper
                        player_instance = LookaheadPlayer(
                            player_id=i,
                            agent=loaded_agents[0],
                            feature_extractor=feature_extractors[0],
                            ruleset_instance=environment.ruleset,
                            depth=depth
                        )

                    players.append(player_instance)

                elif player_type == 'human':
                    players.append(HumanPlayer(
                        player_id=i,
                        game_name="snake",
                        input_event_queue=match_params["human_input_queue"],
                        action_mapper_func=map_key_events_to_snake_actions
                    ))
                else:
                    action_space = environment.action_space.spaces[i] if num_agents > 1 else environment.action_space
                    players.append(RandomPlayer(player_id=i, action_space_for_player=action_space))

            # 4. Initialize Runner
            runner = MatchRunner(environment, players)

            match_seed_str = match_params.get("match_seed", "")
            base_seed = int(match_seed_str) if match_seed_str.isdigit() else None
            human_start_dir = match_params.get("human_start_dir", "RIGHT")

            log("[bold green]Setup complete. Starting match...[/bold green]")

            delay = match_params.get("start_delay", 0)
            if delay > 0:
                for d in range(delay, 0, -1):
                    log(f"[yellow]Match starts in {d}...[/yellow]")
                    if worker.is_cancelled: break
                    await asyncio.sleep(1.0)

            current_game_frames =[]

            # 5. Run Series Loop
            for update in runner.run_series(match_params["num_games"], base_seed=base_seed, human_start_dir=human_start_dir):
                if worker.is_cancelled: break

                if update.type == "log":
                    log(update.payload)
                    if "Starting Game" in update.payload:
                        current_game_frames =[]
                        if renderer: renderer.reset_per_game()

                elif update.type == "frame":
                    render_state = update.payload
                    if match_params["renderer_type"] == "image" and renderer:
                        frame = renderer.render_frame(mode='rgb_array', game_state_override=render_state)
                        if frame is not None:
                            current_game_frames.append(frame)
                            self.app.post_message(ArenaFrameUpdate(frame))
                    else:
                        self.app.post_message(ArenaFrameUpdate(render_state))

                    if sleep_duration > 0:
                        await asyncio.sleep(sleep_duration)

                elif update.type == "result":
                    res = update.payload
                    self.last_completed_game_frames = current_game_frames

                    if num_agents > 1:
                        w_val = res['winner_val']
                        if w_val == 0: w_str = "[cyan]Player 1[/]"
                        elif w_val == 1: w_str = "[magenta]Player 2[/]"
                        else: w_str = "[yellow]Draw[/]"
                        score_str = f"{res['scores'][0]} / {res['scores'][1]}"
                    else:
                        w_str = "[cyan]Finished[/]"
                        score_str = str(res['scores'][0])

                    ui_result = {
                        "game": res['game'],
                        "winner": w_str,
                        "score": score_str,
                        "steps": res['steps']
                    }
                    self.app.post_message(ArenaResult(ui_result))

        except Exception as e:
            error_message = f"FATAL ERROR in Arena Match: {e}"
            log(f"[bold red]{error_message}[/bold red]")
            log(f"[dim]{traceback.format_exc()}[/dim]")
            self.app.notify(error_message, title="Arena Failed", severity="error", timeout=10)
        finally:
            if renderer: renderer.close_display()
            self.match_in_progress = False
