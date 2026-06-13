# src/engine/rulesets/snake/snake_renderer.py

import numpy as np
import os
import sys
import math
from contextlib import redirect_stdout
from typing import Any, Dict, Optional, List, Tuple
from collections import deque

try:
    import pygame
    PYGAME_AVAILABLE = True
except ImportError:
    pygame = None
    PYGAME_AVAILABLE = False

from src.core.base_game_renderer import BaseGameRenderer
from src.core.base_env import BaseEnvironment
from .constants import Point
from .styles import STYLES
from .effects import EFFECT_REGISTRY, NoEffect, lerp_color

class PygameSnakeRenderer(BaseGameRenderer):
    def __init__(self, env_instance_ref: BaseEnvironment, renderer_config: Dict[str, Any]):
        super().__init__(env_instance_ref, renderer_config)
        if not PYGAME_AVAILABLE:
            print("CRITICAL ERROR: Pygame not available. PygameSnakeRenderer cannot function.", flush=True)
            return

        with open(os.devnull, 'w') as f, redirect_stdout(f):
            pygame.init()
        pygame.font.init()

        self.grid_w: int = self.config.get("grid_w", 10)
        self.grid_h: int = self.config.get("grid_h", 10)
        self.block_size: int = self.config.get("block_size", 16)
        self.is_marl: bool = self.config.get("is_marl", self.env.num_agents > 1)

        style_name = self.config.get("style_name", "classic")
        self.style = STYLES.get(style_name, STYLES["classic"])
        self.colors = self.style["colors"]

        self.screen: Optional[pygame.Surface] = None
        self._font: Optional[pygame.font.Font] = None
        self._score_font: Optional[pygame.font.Font] = None

        effects_params = self.config.get("effects_params", {})

        pulse_name = self.config.get("pulse_effect_name", "none")
        pulse_params = effects_params.get(pulse_name, {})
        PulseEffect = EFFECT_REGISTRY["body"].get(pulse_name, NoEffect)
        self.body_effect = PulseEffect(self, pulse_params)

        particle_name = self.config.get("particle_effect_name", "none")
        particle_params = effects_params.get(particle_name, {})
        ParticleEffect = EFFECT_REGISTRY["spawn"].get(particle_name, NoEffect)
        self.spawn_effect = ParticleEffect(self, particle_params)

        self.prev_snake_lengths: List[int] = [0] * self.env.num_agents
        self._last_human_key_event: Optional[int] = None

    def reset_per_game(self):
        self.body_effect.reset()
        self.spawn_effect.reset()
        self.prev_snake_lengths = [0] * self.env.num_agents

    def initialize_display(self, width: int = 0, height: int = 0, caption: str = "Snake Game"):
        if not PYGAME_AVAILABLE: return
        self.screen = pygame.display.set_mode((self.grid_w * self.block_size, self.grid_h * self.block_size))
        pygame.display.set_caption(caption)
        self._get_font(max(12, int(self.block_size * 0.75)))

    def _get_font(self, size: int) -> Optional[pygame.font.Font]:
        if not PYGAME_AVAILABLE: return None
        if self._font is None or self._font.get_height() != size:
            font_path = self.style.get("font_path")
            try:
                if font_path and os.path.exists(font_path):
                    self._font = pygame.font.Font(font_path, size)
                    self._score_font = pygame.font.Font(font_path, int(size * 1.5))
                else:
                    self._font = pygame.font.SysFont("arial", size)
                    self._score_font = pygame.font.SysFont("arial", int(size * 1.5), bold=True)
            except (OSError, pygame.error):
                self._font = pygame.font.Font(pygame.font.get_default_font(), size)
                self._score_font = self._font
        return self._font

    def _detect_food_eaten(self, game_state: Dict[str, Any]):
        snakes_data = game_state.get("snakes_data", [])
        for i, snake_data in enumerate(snakes_data):
            current_length = len(snake_data.get("body", []))
            if current_length > self.prev_snake_lengths[i] and self.prev_snake_lengths[i] > 0:
                eaten_food_pos = snake_data.get("body", deque())[0]
                self.spawn_effect.on_food_eaten(i, eaten_food_pos)
                self.body_effect.on_food_eaten(i, eaten_food_pos)
            self.prev_snake_lengths[i] = current_length

    def render_frame(self, mode: str = 'human', game_state_override: Optional[Dict[str, Any]] = None) -> Optional[np.ndarray]:
        # ... (implementation unchanged)
        if not PYGAME_AVAILABLE or game_state_override is None: return None
        if self._font is None: self._get_font(max(12, int(self.block_size * 0.75)))

        self._detect_food_eaten(game_state_override)
        self.body_effect.update(game_state_override)
        self.spawn_effect.update(game_state_override)

        target_surface = self._get_target_surface(mode)
        if not target_surface: return None

        target_surface.fill(self.colors["background"])

        self._render_food(target_surface, game_state_override)
        if self.is_marl: self._render_marl_snakes(target_surface, game_state_override)
        else: self._render_single_snake(target_surface, game_state_override)

        self.spawn_effect.draw_spawn_effect(target_surface)
        self._render_scores(target_surface, game_state_override)

        if mode == 'human':
            pygame.display.flip()
        elif mode == 'rgb_array':
            return np.transpose(pygame.surfarray.pixels3d(target_surface), axes=(1, 0, 2))
        return None

    def _get_target_surface(self, mode: str) -> Optional[pygame.Surface]:
        # ... (implementation unchanged)
        if mode == 'human':
            if self.screen is None: self.initialize_display()
            return self.screen
        elif mode == 'rgb_array':
            return pygame.Surface((self.grid_w * self.block_size, self.grid_h * self.block_size))
        return None

    def _render_food(self, surface: pygame.Surface, game_state: Dict[str, Any]):
        # ... (implementation unchanged)
        food_pos: Optional[Point] = game_state.get("food")
        if food_pos:
            rect = pygame.Rect((food_pos[0] if isinstance(food_pos, (list, tuple)) else food_pos.x) * self.block_size, (food_pos[1] if isinstance(food_pos, (list, tuple)) else food_pos.y) * self.block_size, self.block_size, self.block_size)
            pygame.draw.rect(surface, self.colors["food_outer"], rect)
            if self.block_size > 5: pygame.draw.rect(surface, self.colors["food_inner"], rect.inflate(-4, -4))

    def _render_single_snake(self, surface: pygame.Surface, game_state: Dict[str, Any]):
        self._render_snake_body(surface, game_state, snake_index=0)

    def _render_marl_snakes(self, surface: pygame.Surface, game_state: Dict[str, Any]):
        for i in range(len(game_state.get("snakes_data", []))):
            self._render_snake_body(surface, game_state, snake_index=i)

    def _render_snake_body(self, surface: pygame.Surface, game_state: Dict[str, Any], snake_index: int):
        # ... (implementation unchanged)
        snake_data = game_state.get("snakes_data", [])[snake_index]
        # FIX: We removed the 'return' so you can actually see the dead snake!

        snake_deque = snake_data.get("body",[])
        total_length = len(snake_deque)
        if total_length == 0: return

        p_id = "p1" if snake_index == 0 else "p2"

        is_human = snake_data.get("is_human", False)
        if is_human:
            c1_head = self.colors.get("food_inner", (255, 215, 0))
            c2_head = (255, 255, 255) # White tip to distinguish from actual food
            c1_body = self.colors.get("food_outer", (218, 165, 32))
            c2_body = self.colors.get("food_inner", (255, 140, 0))
        else:
            c1_head, c2_head = self.colors[f"{p_id}_head_c1"], self.colors[f"{p_id}_head_c2"]
            c1_body, c2_body = self.colors[f"{p_id}_body_c1"], self.colors[f"{p_id}_body_c2"]

        # FIX: Paint the snake gray ONLY if it is dead.
        # Check 'alive' status carefully to prevent live snakes from appearing gray.
        is_actually_dead = snake_data.get("alive") is False
        if is_actually_dead:
            c1_head, c2_head = (130, 130, 130), (180, 180, 180)
            c1_body, c2_body = (90, 90, 90), (130, 130, 130)

        for i, pt in enumerate(snake_deque):
            if i == 0:
                c1_base, c2_base = c1_head, c2_head
            else:
                t_raw = (i - 1) / (total_length - 1) if total_length > 1 else 1.0
                t_scaled = t_raw * 0.7
                c1_base = lerp_color(c1_body, self.colors["background"], t_scaled)
                c2_base = lerp_color(c2_body, self.colors["background"], t_scaled)

            c1, c2 = self.body_effect.draw_body_effect(surface, snake_index, i, c1_base, c2_base)

            rect = pygame.Rect((pt[0] if isinstance(pt, (list, tuple)) else pt.x) * self.block_size, (pt[1] if isinstance(pt, (list, tuple)) else pt.y) * self.block_size, self.block_size, self.block_size)
            pygame.draw.rect(surface, c1, rect)
            if self.block_size > 5: pygame.draw.rect(surface, c2, rect.inflate(-4, -4))

    def _render_scores(self, surface: pygame.Surface, game_state: Dict[str, Any]):
        # ... (implementation unchanged)
        if not self._score_font: return
        margin = max(4, int(self.block_size * 0.3))

        if self.is_marl:
            snakes_data: List[Dict] = game_state.get("snakes_data", [])
            scores = [s_data.get("score", 0) for s_data in snakes_data]
            if len(scores) == 2:
                txt0 = self._score_font.render(str(scores[0]), True, self.colors["text_p1"])
                txt0_bg = self._score_font.render(str(scores[0]), True, self.colors["text_shadow"])
                surface.blit(txt0_bg, [margin + 1, margin + 1])
                surface.blit(txt0, [margin, margin])

                txt1 = self._score_font.render(str(scores[1]), True, self.colors["text_p2"])
                txt1_bg = self._score_font.render(str(scores[1]), True, self.colors["text_shadow"])
                x_pos = surface.get_width() - txt1.get_width() - margin
                surface.blit(txt1_bg, [x_pos + 1, margin + 1])
                surface.blit(txt1, [x_pos, margin])
        else:
            score: int = game_state.get("score", game_state.get("snakes_data", [{}])[0].get("score", 0))
            score_txt = self._score_font.render(str(score), True, self.colors["text_info"])
            score_bg = self._score_font.render(str(score), True, self.colors["text_shadow"])
            surface.blit(score_bg, [margin + 1, margin + 1])
            surface.blit(score_txt, [margin, margin])

    def handle_input(self) -> Optional[Any]:
        if not PYGAME_AVAILABLE or self.screen is None: return None
        action = None
        self._last_human_key_event = None # Clear at the start of each frame's input poll.
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "QUIT_GAME_SIGNAL"
            if event.type == pygame.KEYDOWN:
                self._last_human_key_event = event.key # Store the raw key for ArenaHumanPlayer.
                # The old logic for abstract actions can remain for other potential uses.
                if self.human_input_action_map and event.key in self.human_input_action_map:
                    action = self.human_input_action_map[event.key]
        self._last_human_action = action
        return action

    def get_last_human_key_event(self, clear_after_read: bool = True) -> Optional[int]:
        """Returns the last raw pygame keydown event key for the Arena service."""
        key_event = self._last_human_key_event
        if clear_after_read:
            self._last_human_key_event = None
        return key_event

    def close_display(self):
        # ... (implementation unchanged)
        if PYGAME_AVAILABLE and self.screen:
            try: pygame.display.quit()
            except Exception: pass
        self.screen = None
        self._font = None
        self._score_font = None
