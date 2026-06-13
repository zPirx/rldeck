# apps/tui/tabs/arena/ascii_renderer.py
import math
from typing import Dict, Any, Tuple
from collections import deque

from rich.text import Text
from textual.widgets import Static

from src.engine.rulesets.snake.constants import Point

def render_game_state_to_ascii(game_state: Dict[str, Any], widget_size: Tuple[int, int]) -> Text:
    """Renders the game state to a visually square, centered ASCII grid."""
    grid_w, grid_h = game_state.get("grid_size", (16, 16))
    snakes = game_state.get("snakes_data", [])
    food = game_state.get("food")
    widget_w, widget_h = widget_size

    if grid_w <= 0 or grid_h <= 0 or widget_w <= 4 or widget_h <= 4:
        return Text("Grid or Widget too small", justify="center", style="dim")

    char_aspect_ratio = 2.0
    scale = min((widget_w - 2) / grid_w, ((widget_h - 2) * char_aspect_ratio) / grid_h)
    render_w = math.floor(grid_w * scale)
    render_h = math.floor(grid_h * scale / char_aspect_ratio)
    offset_x = (widget_w - render_w) // 2
    offset_y = (widget_h - render_h) // 2

    style_canvas = [["on #2d2d2d" for _ in range(render_w)] for _ in range(render_h)]
    color_theme = {
        "FOOD": "on #ffaf00", "SNAKE_0_HEAD": "on #ff5f87", "SNAKE_0_BODY": "on #d7005f",
        "SNAKE_1_HEAD": "on #af87ff", "SNAKE_1_BODY": "on #5f5faf",
    }

    game_objects = []
    if food: game_objects.append((Point(food['x'], food['y']), "FOOD"))
    for i, snake_data in enumerate(snakes):
        if snake_data.get("alive"):
            body_deque: deque = snake_data.get("body", deque())
            if body_deque:
                body = [Point(p['x'], p['y']) for p in body_deque]
                game_objects.append((body[0], f"SNAKE_{i}_HEAD"))
                for segment in body[1:]: game_objects.append((segment, f"SNAKE_{i}_BODY"))

    for point, obj_type in game_objects:
        start_cx = math.floor(point.x * render_w / grid_w)
        end_cx = math.ceil((point.x + 1) * render_w / grid_w)
        start_cy = math.floor(point.y * render_h / grid_h)
        end_cy = math.ceil((point.y + 1) * render_h / grid_h)

        for cy in range(start_cy, end_cy):
            for cx in range(start_cx, end_cx):
                if 0 <= cy < render_h and 0 <= cx < render_w:
                    style_canvas[cy][cx] = color_theme.get(obj_type, "on #2d2d2d")

    text = Text()
    if offset_y > 1: text.append("\n" * (offset_y - 1))
    if offset_y > 0: text.append(" " * (offset_x - 1) + "╭" + "─" * render_w + "╮\n", style="grey50")
    for y in range(render_h):
        text.append(" " * (offset_x - 1) + "│", style="grey50")
        for x in range(render_w): text.append(" ", style=style_canvas[y][x])
        text.append("│\n", style="grey50")
    if offset_y + render_h < widget_h:
        text.append(" " * (offset_x - 1) + "╰" + "─" * render_w + "╯", style="grey50")
    return text


class AsciiGameRendererWidget(Static):
    """A widget to display the game frames as scaled ASCII art."""
    def update_frame(self, game_state: Dict[str, Any]):
        widget_size = (self.size.width, self.size.height)
        if widget_size[0] > 0 and widget_size[1] > 0:
            ascii_art = render_game_state_to_ascii(game_state, widget_size)
            self.update(ascii_art)
