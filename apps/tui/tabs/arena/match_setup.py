# apps/tui/tabs/arena/match_setup.py
from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import Select, Input, Label

from .player_setup import PlayerSetupWidget

class MatchSetup(Vertical):
    """A widget for configuring an arena match's global settings."""

    def compose(self) -> ComposeResult:
        self.border_title = "Match Setup"
        with Horizontal(id="arena-player-setups"):
            yield PlayerSetupWidget(player_id=0, id="player_setup_0")
            yield PlayerSetupWidget(player_id=1, id="player_setup_1")
        with Horizontal(classes="quick-settings-bar"):
            yield Label("Games:")
            yield Input(value="5", type="integer", id="num_games_input")
            yield Label("Grid:")
            yield Select([("Loading...", "")], id="arena_grid_size_select", allow_blank=False)
            yield Label("FPS:")
            yield Select(
                [("7", 7.0), ("15", 15.0), ("30", 30.0), ("60", 60.0), ("Max", 240.0)],
                value=30.0,
                id="arena_fps_select",
                allow_blank=False
            )
            yield Label("Res:")
            yield Select([("Auto", "Auto"), ("320", "320x320"), ("480", "480x480"), ("640", "640x640")], value="Auto", id="arena_res_select", allow_blank=False)
            yield Label("Depth:")
            depth_opts = [(str(i), i) for i in range(1, 11)]
            yield Select(depth_opts, value=3, id="arena_depth_input", allow_blank=False)
            yield Label("Eps:")
            yield Input(value="0.0", type="number", id="arena_eps_input", tooltip="Epsilon (e.g. 0.05). Adds randomness to break infinite loops.")
            yield Label("Seed:")
            yield Input(placeholder="Rand", id="arena_seed_input")
            yield Label("Delay:")
            yield Input(value="0", type="integer", id="arena_delay_input", tooltip="Countdown before match starts (seconds).")
            yield Label("H-Dir:")
            yield Select([("→", "RIGHT"), ("←", "LEFT"), ("↑", "UP"), ("↓", "DOWN")], value="RIGHT", id="arena_human_dir_select", allow_blank=False)

    def on_mount(self) -> None:
        grid_select = self.query_one("#arena_grid_size_select", Select)
        grid_options = self.app.view_model.get_available_grid_sizes()
        grid_select.set_options([(opt, opt) for opt in grid_options if opt != "Custom..."])
        grid_select.value = "16x16"
