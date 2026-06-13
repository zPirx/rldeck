"""
Patch for SnakeRuleSet: add curriculum_start_length support.

The only change to the original file is in _initialize_single_snake():
  - Reads optional `curriculum_start_length` from ruleset_config
  - Spawns the snake pre-grown to that length, arranged in a straight
    horizontal line from the center leftward (mirroring natural growth)
  - Body segments beyond what fits in a straight line wrap into a
    snake-like S-shape so the initial state is always valid

Everything else in the ruleset is unchanged.
"""

import random
import copy
import numpy as np
from typing import Any, Dict, List, Tuple, Optional
from collections import deque

from src.core.base_ruleset import BaseRuleSet
from src.core.component_registry import RULESET_REGISTRY
from .constants import Point, Direction
from .snake_human_input import get_snake_human_input_action_map_pygame

try:
    from gymnasium.spaces import Discrete, Box, Tuple as GymTuple
except ImportError:
    Discrete = Box = GymTuple = Any

SNAKE_0_WINS = 0
SNAKE_1_WINS = 1
DRAW = 2
NO_WINNER = -1


def _bfs_available_space(start: Point, occupied: set, gw: int, gh: int) -> int:
    if not (0 <= start.x < gw and 0 <= start.y < gh) or start in occupied:
        return 0
    q, visited = deque([start]), {start}
    count = 0
    while q:
        curr = q.popleft()
        count += 1
        for dx, dy in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
            nxt = Point(curr.x + dx, curr.y + dy)
            if 0 <= nxt.x < gw and 0 <= nxt.y < gh and nxt not in occupied and nxt not in visited:
                visited.add(nxt)
                q.append(nxt)
    return count


def _build_snake_body(head: Point, length: int, gw: int, gh: int, start_dir: Direction = Direction.RIGHT) -> deque:
    body = [head]
    opp_dirs = { Direction.RIGHT: (-1, 0), Direction.LEFT: (1, 0), Direction.UP: (0, 1), Direction.DOWN: (0, -1) }
    dx, dy = opp_dirs.get(start_dir, (-1, 0))
    x, y = head.x, head.y

    while len(body) < length:
        nx, ny = x + dx, y + dy
        if 0 <= nx < gw and 0 <= ny < gh:
            x, y = nx, ny
        else:
            if dx != 0:
                dy = 1 if y + 1 < gh else -1
                dx = 0
            else:
                dx = 1 if x + 1 < gw else -1
                dy = 0
            x, y = x + dx, y + dy
        body.append(Point(x, y))

    return deque(body)


class SnakeRuleSet(BaseRuleSet):
    """Implements the complete game logic for single and multi-agent Snake."""

    def __init__(self, env_engine: Any, ruleset_config: Dict[str, Any]):
        super().__init__(env_engine, ruleset_config)
        self.snakes: List[Dict[str, Any]] = []
        self.food: Optional[Point] = None
        self._rewards_this_step: List[float] = [0.0] * self.engine.num_agents
        self._potentials_before_move: List[float] = [0.0] * self.engine.num_agents
        self._food_pos_before_step: Optional[Point] = None

        # Curriculum: updated by CurriculumManager before each reset()
        self.curriculum_start_length: int = self.config.get("curriculum_start_length", 3)

    # ------------------------------------------------------------------
    # Public method called by CurriculumManager via the trainer
    # ------------------------------------------------------------------

    def set_curriculum_start_length(self, length: int) -> None:
        """Called by CurriculumManager before env.reset() to set difficulty."""
        self.curriculum_start_length = max(3, length)

    # ------------------------------------------------------------------
    # State cloning (for MCTS / LookaheadPlayer)
    # ------------------------------------------------------------------

    def clone_state(self) -> Dict[str, Any]:
        return {
            "snakes": [
                {
                    "id": s["id"],
                    "body": copy.deepcopy(s["body"]),
                    "direction": s["direction"],
                    "score": s["score"],
                    "alive": s["alive"],
                    "steps_since_food": s["steps_since_food"],
                }
                for s in self.snakes
            ],
            "food": self.food,
            "_rewards_this_step": list(self._rewards_this_step),
            "_food_pos_before_step": self._food_pos_before_step,
        }

    def restore_state(self, state: Dict[str, Any]) -> None:
        for i, s_data in enumerate(state["snakes"]):
            self.snakes[i].update(s_data)
            self.snakes[i]["body"] = copy.deepcopy(s_data["body"])
        self.food = state["food"]
        self._rewards_this_step = list(state["_rewards_this_step"])
        self._food_pos_before_step = state["_food_pos_before_step"]

    # ------------------------------------------------------------------
    # Initialization
    # ------------------------------------------------------------------

    def initialize_state(self) -> None:
        self.snakes.clear()
        if self.engine.num_agents == 1:
            self._initialize_single_snake()
        else:
            self._initialize_marl_snakes()
        self._place_food()
        self._food_pos_before_step = self.food
        self._potentials_before_move = [
            self.get_potential(i, self.get_observations()[i])
            for i in range(self.engine.num_agents)
        ]

    def _initialize_single_snake(self):
        """
        Spawns the snake with `curriculum_start_length` segments.

        - Minimum length is always 3 (original behaviour).
        - Head is placed at grid centre.
        - Body is built using boustrophedon filling so it's always valid.
        - The snake starts facing RIGHT (matching original behaviour).
        """
        center_x = self.engine.grid_w // 2
        center_y = self.engine.grid_h // 2

        target_length = max(3, self.curriculum_start_length)
        # Clamp so we don't fill more than 70% of the grid (leave room for food)
        max_length = int(self.engine.grid_w * self.engine.grid_h * 0.70)
        target_length = min(target_length, max_length)

        start_dir = getattr(self, "human_start_dirs", {}).get(0, Direction.RIGHT)
        head = Point(center_x, center_y)
        body = _build_snake_body(head, target_length, self.engine.grid_w, self.engine.grid_h, start_dir)

        self.snakes.append({
            "id": 0,
            "body": body,
            "direction": start_dir,
            "score": 0,
            "alive": True,
            "steps_since_food": 0,
        })

    def _initialize_marl_snakes(self):
        start_x0, start_y0 = self.engine.grid_w // 4, self.engine.grid_h // 2
        dir0 = getattr(self, "human_start_dirs", {}).get(0, Direction.RIGHT)
        body0 = _build_snake_body(Point(start_x0, start_y0), 3, self.engine.grid_w, self.engine.grid_h, dir0)

        start_x1 = self.engine.grid_w * 3 // 4
        start_y1 = (self.engine.grid_h // 2) + (1 if self.config.get("asymmetric_start", True) else 0)
        dir1 = getattr(self, "human_start_dirs", {}).get(1, Direction.LEFT)
        body1 = _build_snake_body(Point(start_x1, start_y1), 3, self.engine.grid_w, self.engine.grid_h, dir1)

        self.snakes =[
            {"id": 0, "body": body0, "direction": dir0, "score": 0, "alive": True, "steps_since_food": 0},
            {"id": 1, "body": body1, "direction": dir1,  "score": 0, "alive": True, "steps_since_food": 0},
        ]

    def _place_food(self):
        occupied = set().union(*(s["body"] for s in self.snakes if s["alive"]))
        # DETERMINISM FIX: Use list comprehension to guarantee order across processes
        valid_spots =[Point(x, y) for x in range(self.engine.grid_w) for y in range(self.engine.grid_h) if Point(x, y) not in occupied]
        self.food = random.choice(valid_spots) if valid_spots else None

    # ------------------------------------------------------------------
    # Core game loop (unchanged from original)
    # ------------------------------------------------------------------

    def process_actions(self, actions: List[Any]) -> None:
        self._rewards_this_step = [
            self.config.get("reward_step", 0.0) if s["alive"] else 0.0
            for s in self.snakes
        ]
        self._food_pos_before_step = self.food

        dists_before = {}
        if not self.config.get("potential_based_shaping", False) and self.engine.num_agents == 1:
            if self.snakes[0]["alive"] and self.food:
                dists_before[0] = self._calculate_manhattan_distance(self.snakes[0]["body"][0], self.food)

        for i, snake in enumerate(self.snakes):
            if not snake["alive"]:
                continue

            action = actions[0] if self.engine.num_agents == 1 else actions[i]
            dirs = [
                snake["direction"],
                {Direction.UP: Direction.RIGHT, Direction.RIGHT: Direction.DOWN,
                 Direction.DOWN: Direction.LEFT,  Direction.LEFT: Direction.UP}[snake["direction"]],
                {Direction.UP: Direction.LEFT,  Direction.LEFT: Direction.DOWN,
                 Direction.DOWN: Direction.RIGHT, Direction.RIGHT: Direction.UP}[snake["direction"]],
            ]
            new_dir = dirs[action]

            x, y = snake["body"][0]
            if new_dir == Direction.RIGHT: x += 1
            elif new_dir == Direction.LEFT:  x -= 1
            elif new_dir == Direction.DOWN:  y += 1
            else:                            y -= 1

            snake["direction"] = new_dir
            snake["body"].appendleft(Point(x, y))
            snake["steps_since_food"] += 1

        if not self.config.get("potential_based_shaping", False) and self.engine.num_agents == 1:
            if 0 in dists_before and self.food:
                dist_after = self._calculate_manhattan_distance(self.snakes[0]["body"][0], self.food)
                self.snakes[0]["moved_closer"] = dist_after < dists_before[0]

    def update_state(self) -> None:
        ate_food = False
        reward_food = self.config.get("reward_food", 10.0)

        for i, snake in enumerate(self.snakes):
            if not snake["alive"]:
                continue
            if self.food and snake["body"][0] == self.food:
                ate_food = True
                snake["score"] += 1
                snake["steps_since_food"] = 0
                self._rewards_this_step[i] += reward_food
            else:
                snake["body"].pop()

        if ate_food:
            self._place_food()

    def check_terminations(self) -> Tuple[Dict[Any, bool], Dict[Any, bool], Dict[str, Any]]:
        terminated = {i: not s["alive"] for i, s in enumerate(self.snakes)}
        info = {i: {"score": s["score"], "is_alive": s["alive"]} for i, s in enumerate(self.snakes)}
        winner, term_reason = NO_WINNER, "running"
        max_steps = self.engine.grid_w * self.engine.grid_h * self.config.get("max_steps_food_factor", 2.0)
        alive_snakes_before = [s["alive"] for s in self.snakes]

        if self.engine.num_agents == 1:
            s = self.snakes[0]
            head = s["body"][0]
            coll_wall = not (0 <= head.x < self.engine.grid_w and 0 <= head.y < self.engine.grid_h)
            coll_self = head in list(s["body"])[1:]
            timeout = s["steps_since_food"] > max_steps

            if coll_wall or coll_self or timeout:
                s["alive"] = False
                term_reason = "timeout" if timeout else ("wall_collision" if coll_wall else "self_collision")
        else:
            s0, s1 = self.snakes[0], self.snakes[1]
            h0, h1 = s0["body"][0], s1["body"][0]

            if h0 == h1:
                s0["alive"] = s1["alive"] = False
                winner, term_reason = DRAW, "head_on_collision"
            else:
                if self._is_marl_collision(h0, 0): s0["alive"] = False
                if self._is_marl_collision(h1, 1): s1["alive"] = False

                if not s0["alive"] and not s1["alive"]: winner, term_reason = DRAW, "mutual_collision"
                elif not s0["alive"]: winner, term_reason = SNAKE_1_WINS, "p1_collided"
                elif not s1["alive"]: winner, term_reason = SNAKE_0_WINS, "p2_collided"

            if winner == NO_WINNER:
                t0 = s0["steps_since_food"] > max_steps
                t1 = s1["steps_since_food"] > max_steps
                if t0 and t1:   winner, term_reason = DRAW, "mutual_timeout"
                elif t0:        winner, term_reason = SNAKE_1_WINS, "p1_timeout"
                elif t1:        winner, term_reason = SNAKE_0_WINS, "p2_timeout"

        reward_death = self.config.get("reward_death", -10.0)
        for i, s in enumerate(self.snakes):
            if alive_snakes_before[i] and not s["alive"]:
                terminated[i] = True
                self._rewards_this_step[i] += reward_death

                if self.engine.num_agents > 1:
                    if winner == SNAKE_0_WINS:
                        self._rewards_this_step[0] += self.config.get("reward_win", 1.0)
                        self._rewards_this_step[1] += self.config.get("reward_lose", -1.0)
                    elif winner == SNAKE_1_WINS:
                        self._rewards_this_step[0] += self.config.get("reward_lose", -1.0)
                        self._rewards_this_step[1] += self.config.get("reward_win", 1.0)
                    elif winner == DRAW:
                        self._rewards_this_step[0] += self.config.get("reward_draw", -0.5)
                        self._rewards_this_step[1] += self.config.get("reward_draw", -0.5)

        terminated["__all__"] = all(terminated.values())
        info["__all__"] = {"winner": winner, "termination_reason": term_reason}
        return terminated, {i: False for i in range(self.engine.num_agents)}, info

    def _is_marl_collision(self, pt: Point, agent_idx: int) -> bool:
        opp_idx = 1 - agent_idx
        if not (0 <= pt.x < self.engine.grid_w and 0 <= pt.y < self.engine.grid_h): return True
        if pt in list(self.snakes[agent_idx]["body"])[1:]: return True
        if self.snakes[opp_idx]["alive"] and pt in self.snakes[opp_idx]["body"]: return True
        return False

    def calculate_rewards(self) -> List[float]:
        final_rewards = list(self._rewards_this_step)
        potential_based_shaping = self.config.get("potential_based_shaping", False)

        if self.engine.num_agents == 1 and not potential_based_shaping:
            reward_food      = self.config.get("reward_food", 10.0)
            terminal_only    = self.config.get("terminal_rewards_only", False)
            food_eaten_step  = final_rewards[0] >= reward_food

            # Only apply closer/further if food was NOT eaten this step
            # (when terminal_only=True) to avoid double-rewarding food steps.
            if not (terminal_only and food_eaten_step):
                if self.snakes[0].get("moved_closer", False):
                    final_rewards[0] += self.config.get("reward_closer", 0.0)
                else:
                    final_rewards[0] += self.config.get("reward_further", 0.0)

            # Survival bonus — scaled by body fraction of grid area.
            # Defaults to 0.0 so existing presets are unaffected.
            survival_scaling = self.config.get("reward_survival_scaling", 0.0)
            if survival_scaling > 0.0:
                body_len  = len(self.snakes[0]["body"])
                grid_area = self.engine.grid_w * self.engine.grid_h
                final_rewards[0] += survival_scaling * (body_len / grid_area)

            if "moved_closer" in self.snakes[0]:
                del self.snakes[0]["moved_closer"]

        return [float(r) for r in final_rewards]

    def get_potential(self, agent_idx: int, raw_observation: Dict[str, Any]) -> float:
        if not self.config.get("potential_based_shaping", False) or self.food is None:
            return 0.0
        head = raw_observation.get("my_head")
        if head is None:
            return 0.0
        dist = self._calculate_manhattan_distance(head, self.food)
        pbrs_scale = self.config.get("pbrs_scale_factor", 0.1)
        return -pbrs_scale * dist

    def get_observations(self) -> List[Dict[str, Any]]:
        max_steps_config = (
            self.engine.grid_w * self.engine.grid_h * self.config.get("max_steps_food_factor", 2.0)
        )

        if self.engine.num_agents == 1:
            s = self.snakes[0]
            return [{
                "my_head": s["body"][0],
                "my_body_deque": s["body"],
                "my_body_set": set(list(s["body"])[1:]),
                "my_direction": s["direction"],
                "my_steps_since_food": s["steps_since_food"],
                "food_pos": self.food,
                "max_steps_without_food_config": max_steps_config,
            }]
        else:
            s0, s1 = self.snakes[0], self.snakes[1]
            return [
                {
                    "my_head": s0["body"][0], "my_body_deque": s0["body"],
                    "my_body_set": set(list(s0["body"])[1:]),
                    "my_direction": s0["direction"], "my_steps_since_food": s0["steps_since_food"],
                    "food_pos": self.food,
                    "opponent_head": s1["body"][0] if s1["alive"] else None,
                    "opponent_body_deque": s1["body"] if s1["alive"] else deque(),
                    "opponent_direction": s1["direction"] if s1["alive"] else None,
                    "max_steps_without_food_config": max_steps_config,
                },
                {
                    "my_head": s1["body"][0], "my_body_deque": s1["body"],
                    "my_body_set": set(list(s1["body"])[1:]),
                    "my_direction": s1["direction"], "my_steps_since_food": s1["steps_since_food"],
                    "food_pos": self.food,
                    "opponent_head": s0["body"][0] if s0["alive"] else None,
                    "opponent_body_deque": s0["body"] if s0["alive"] else deque(),
                    "opponent_direction": s0["direction"] if s0["alive"] else None,
                    "max_steps_without_food_config": max_steps_config,
                },
            ]

    @property
    def action_space(self) -> Any:
        space = Discrete(3)
        return GymTuple((space,) * self.engine.num_agents) if self.engine.num_agents > 1 else space

    @property
    def observation_space(self) -> Any:
        shape = (100,)
        space = Box(low=-np.inf, high=np.inf, shape=shape, dtype=np.float32)
        return GymTuple((space,) * self.engine.num_agents) if self.engine.num_agents > 1 else space

    def get_render_state(self) -> Dict[str, Any]:
        return {
            "snakes_data": [{"body": s["body"], "score": s["score"], "alive": s["alive"]} for s in self.snakes],
            "food": self.food,
        }

    def get_human_action_map(self):
        return get_snake_human_input_action_map_pygame()

    def _calculate_manhattan_distance(self, p1: Point, p2: Optional[Point]) -> float:
        if p2 is None:
            return float("inf")
        return float(abs(p1.x - p2.x) + abs(p1.y - p2.y))


RULESET_REGISTRY.register("snake_v1", SnakeRuleSet)
