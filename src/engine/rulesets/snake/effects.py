# src/engine/rulesets/snake/effects.py
from typing import Deque, List, Tuple, Dict, Any
from collections import deque
import random
import math
import sys
import pygame

def get_complementary_color(color: Tuple[int, int, int]) -> Tuple[int, int, int]:
    """Calculates the complementary color."""
    r, g, b = color
    if r == g == b:
        return (255 - r, 255 - g, 255 - b)

    hsv = pygame.Color(*color).hsva
    complementary_hue = (hsv[0] + 180) % 360
    comp_color = pygame.Color(0)
    comp_color.hsva = (complementary_hue, hsv[1], hsv[2], hsv[3])
    return (comp_color.r, comp_color.g, comp_color.b)

def lerp_color(color1: Tuple[int, int, int], color2: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    """Linearly interpolate between two RGB colors."""
    t = max(0.0, min(1.0, t))
    r = int(color1[0] + (color2[0] - color1[0]) * t)
    g = int(color1[1] + (color2[1] - color1[1]) * t)
    b = int(color1[2] + (color2[2] - color1[2]) * t)
    return (r, g, b)

class BaseEffect:
    """Abstract base class for all visual effects."""
    def __init__(self, renderer, params: Dict[str, Any]):
        self.renderer = renderer
        self.colors = renderer.colors
        self.params = params
    def update(self, game_state: Dict[str, Any]):
        pass
    def draw_body_effect(self, surface: pygame.Surface, snake_index: int, segment_index: int, base_color1: Tuple[int, int, int], base_color2: Tuple[int, int, int]) -> Tuple[Tuple[int, int, int], Tuple[int, int, int]]:
        return base_color1, base_color2
    def draw_spawn_effect(self, surface: pygame.Surface):
        pass
    def on_food_eaten(self, snake_index: int, food_pos: Any):
        pass
    def reset(self):
        pass

class NoEffect(BaseEffect):
    """A null effect that does nothing."""
    pass

class Pulse:
    """Represents a single traveling pulse."""
    def __init__(self, lifetime: int, speed: float):
        self.position = 1.0
        self.lifetime = lifetime
        self.initial_lifetime = lifetime
        self.speed = speed

    def update(self):
        self.position += self.speed
        self.lifetime -= 1

class ComplementaryPulseEffect(BaseEffect):
    def __init__(self, renderer, params: Dict[str, Any]):
        super().__init__(renderer, params)
        self.snake_pulses: List[Deque[Pulse]] = [deque() for _ in range(self.renderer.env.num_agents)]
        self.LIFETIME = self.params.get("lifetime", 5)
        self.SPEED = self.params.get("speed", 2)
        self.WIDTH = self.params.get("width", 1)
        self.INTENSITY = self.params.get("intensity", 1)

    def reset(self):
        for pulses in self.snake_pulses:
            pulses.clear()

    def on_food_eaten(self, snake_index: int, food_pos: Any):
        self.snake_pulses[snake_index].append(Pulse(self.LIFETIME, self.SPEED))

    def update(self, game_state: Dict[str, Any]):
        for i in range(len(self.snake_pulses)):
            updated_pulses = deque()
            snake_len = len(game_state.get("snakes_data", [{}])[i].get("body", []))
            for pulse in self.snake_pulses[i]:
                pulse.update()
                if pulse.lifetime > 0 and pulse.position < snake_len + self.WIDTH:
                    updated_pulses.append(pulse)
            self.snake_pulses[i] = updated_pulses

    def draw_body_effect(self, surface: pygame.Surface, snake_index: int, segment_index: int, base_color1: Tuple[int, int, int], base_color2: Tuple[int, int, int]) -> Tuple[Tuple[int, int, int], Tuple[int, int, int]]:
        if not self.snake_pulses[snake_index]:
            return base_color1, base_color2

        final_c1, final_c2 = base_color1, base_color2

        for pulse in self.snake_pulses[snake_index]:
            distance = abs(segment_index - pulse.position)
            falloff = math.exp(-(distance**2) / (2 * self.WIDTH**2))
            lifetime_factor = (pulse.lifetime / pulse.initial_lifetime)**0.5

            if falloff > 0.01:
                comp_color1 = get_complementary_color(base_color1)
                comp_color2 = get_complementary_color(base_color2)
                interp_factor = falloff * lifetime_factor * self.INTENSITY
                final_c1 = lerp_color(final_c1, comp_color1, interp_factor)
                final_c2 = lerp_color(final_c2, comp_color2, interp_factor)

        return final_c1, final_c2

class TravelingPulseEffect(BaseEffect):
    def __init__(self, renderer, params: Dict[str, Any]):
        super().__init__(renderer, params)
        self.snake_pulses: List[Deque[Pulse]] = [deque() for _ in range(self.renderer.env.num_agents)]
        self.LIFETIME = self.params.get("lifetime", 4)
        self.SPEED = self.params.get("speed", 2.0)
        self.WIDTH = self.params.get("width", 1.5)
        self.BASE_INTENSITY = self.params.get("base_intensity", 1)
        self.TAIL_INTENSITY_MULTIPLIER = self.params.get("tail_intensity_multiplier", 0.0) # Not needed for this style

    def reset(self):
        for pulses in self.snake_pulses:
            pulses.clear()

    def on_food_eaten(self, snake_index: int, food_pos: Any):
        self.snake_pulses[snake_index].append(Pulse(self.LIFETIME, self.SPEED))

    def update(self, game_state: Dict[str, Any]):
        for i in range(len(self.snake_pulses)):
            updated_pulses = deque()
            snake_len = len(game_state.get("snakes_data", [{}])[i].get("body", []))
            for pulse in self.snake_pulses[i]:
                pulse.update()
                if pulse.lifetime > 0 and pulse.position < snake_len + 5:
                    updated_pulses.append(pulse)
            self.snake_pulses[i] = updated_pulses

    def draw_body_effect(self, surface: pygame.Surface, snake_index: int, segment_index: int, base_color1: Tuple[int, int, int], base_color2: Tuple[int, int, int]) -> Tuple[Tuple[int, int, int], Tuple[int, int, int]]:
        if not self.snake_pulses[snake_index]:
            return base_color1, base_color2

        total_brightness_multiplier = 1.0
        snake_len = self.renderer.prev_snake_lengths[snake_index]

        for pulse in self.snake_pulses[snake_index]:
            distance = abs(segment_index - pulse.position)
            falloff = math.exp(-(distance**2) / (2 * self.WIDTH**2))
            intensity = 1.0 + self.BASE_INTENSITY
            total_brightness_multiplier += (intensity - 1.0) * falloff

        if total_brightness_multiplier > 1.0:
            final_c1 = tuple(min(255, int(c * total_brightness_multiplier)) for c in base_color1)
            final_c2 = tuple(min(255, int(c * total_brightness_multiplier)) for c in base_color2)
            return final_c1, final_c2

        return base_color1, base_color2

class Particle:
    """Represents a single particle."""
    def __init__(self, x: float, y: float, vx: float, vy: float, lifetime: int, color: Tuple[int, int, int]):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.lifetime = lifetime
        self.initial_lifetime = lifetime
        self.color = color

    def update(self, gravity: float):
        self.x += self.vx
        self.y += self.vy
        self.vy += gravity
        self.lifetime -= 1

class SimpleParticleEffect(BaseEffect):
    def __init__(self, renderer, params: Dict[str, Any]):
        super().__init__(renderer, params)
        self.particles: List[Particle] = []
        self.NUM_PARTICLES = self.params.get("count", 7)
        self.LIFETIME = self.params.get("lifetime", 25)
        self.SPEED = self.params.get("speed", 2.0)
        self.GRAVITY = self.params.get("gravity", 0.15)
        self.SIZE_DIVISOR = self.params.get("size_divisor", 6.0)

    def reset(self):
        self.particles.clear()

    def on_food_eaten(self, snake_index: int, food_pos: Any):
        if not food_pos: return
        center_x = (food_pos.x + 0.5) * self.renderer.block_size
        center_y = (food_pos.y + 0.5) * self.renderer.block_size

        food_color = self.colors["food_inner"]

        for _ in range(self.NUM_PARTICLES):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(0.5, 1.0) * self.SPEED
            vx = math.cos(angle) * speed
            vy = math.sin(angle) * speed
            lifetime = random.randint(self.LIFETIME // 2, self.LIFETIME)

            particle_color = food_color
            self.particles.append(Particle(center_x, center_y, vx, vy, lifetime, particle_color))

    def update(self, game_state: Dict[str, Any]):
        self.particles = [p for p in self.particles if p.lifetime > 0]
        for p in self.particles:
            p.update(self.GRAVITY)

    def draw_spawn_effect(self, surface: pygame.Surface):
        for p in self.particles:
            final_color = lerp_color(self.colors["background"], p.color, p.lifetime / p.initial_lifetime)
            size = max(1, (p.lifetime / p.initial_lifetime) * (self.renderer.block_size / self.SIZE_DIVISOR))
            pygame.draw.circle(surface, final_color, (int(p.x), int(p.y)), int(size))

EFFECT_REGISTRY = {
    "body": {
        "none": NoEffect,
        "complementary": ComplementaryPulseEffect,
        "traveling": TravelingPulseEffect,
    },
    "spawn": {
        "none": NoEffect,
        "simple_particles": SimpleParticleEffect,
    }
}
