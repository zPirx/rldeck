# apps/tui/tabs/arena_settings_tab.py
from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll, Grid
from textual.widgets import Checkbox, Select, Label
from typing import Dict, Any, List

# Rendering Backend Options
RENDERER_BACKENDS = [
    ("Image (Auto-detect Best)", "image"),
    ("Sixel (High Quality)", "sixel"),
    ("Halfcell (Good Compatibility)", "halfcell"),
    ("Unicode (Basic Blocks)", "unicode"),
    ("ASCII (Text Only)", "ascii")
]

# Arena Match Resolution Options
ARENA_RESOLUTIONS = [
    ("Auto (Fit to Grid)", "Auto"),
    ("320x320", "320x320"),
    ("480x480", "480x480"),
    ("640x640", "640x640"),
    ("800x800", "800x800"),
]

# Live View Resolution Options for training videos
LIVE_RESOLUTIONS = [
    ("Original (From Training Config)", "Original"),
    ("160x160", "160x160"),
    ("320x320", "320x320"),
    ("480x480", "480x480"),
]

class ArenaSettingsTab(Vertical):
    """A tab for configuring Arena and live rendering behavior."""

    def compose(self) -> ComposeResult:
        """Compose the layout for arena settings."""
        with VerticalScroll():
            with Vertical(id="arena_backend_group", classes="settings-group") as vs:
                vs.border_title = "Rendering Backend"
                yield Select(
                    RENDERER_BACKENDS,
                    id="arena_renderer_select",
                    allow_blank=False,
                    value="image",
                    tooltip="Select the technology used to draw the game frames in the terminal."
                )

            with Vertical(id="arena_resolution_group", classes="settings-group") as vs:
                vs.border_title = "Arena Match Resolution"
                yield Select(
                    ARENA_RESOLUTIONS,
                    id="arena_match_resolution_select",
                    allow_blank=False,
                    value="Auto",
                    tooltip="Set the window size for Arena matches. 'Auto' fits the grid with a default block size."
                )

            with Vertical(id="live_view_resolution_group", classes="settings-group") as vs:
                vs.border_title = "Live Training Video Resolution"
                yield Select(
                    LIVE_RESOLUTIONS,
                    id="live_view_resolution_select",
                    allow_blank=False,
                    value="320x320",
                    tooltip="Set the resolution for high-score videos generated during live training."
                )

            with Vertical(id="arena_behavior_group", classes="settings-group") as vs:
                vs.border_title = "Arena Behavior"
                with Vertical(classes="checkbox-container"):
                    yield Checkbox(
                        "Only show final checkpoints in Agent Select",
                        id="arena_show_final_only_chk",
                        value=True
                    )

    def get_settings(self) -> Dict[str, Any]:
        """Returns the current state of the controls."""
        return {
            "arena_renderer_backend": self.query_one("#arena_renderer_select").value,
            "arena_match_resolution": self.query_one("#arena_match_resolution_select").value,
            "live_view_resolution": self.query_one("#live_view_resolution_select").value,
            "arena_show_final_only": self.query_one("#arena_show_final_only_chk").value,
        }

    def set_settings(self, settings: Dict[str, Any]):
        """Sets the state of the controls from a settings dictionary."""
        backend = settings.get("arena_renderer_backend", "image")
        valid_backends = [opt[1] for opt in RENDERER_BACKENDS]
        self.query_one("#arena_renderer_select").value = backend if backend in valid_backends else "image"

        arena_res = settings.get("arena_match_resolution", "Auto")
        valid_arena_res = [opt[1] for opt in ARENA_RESOLUTIONS]
        self.query_one("#arena_match_resolution_select").value = arena_res if arena_res in valid_arena_res else "Auto"

        live_res = settings.get("live_view_resolution", "320x320")
        valid_live_res = [opt[1] for opt in LIVE_RESOLUTIONS]
        self.query_one("#live_view_resolution_select").value = live_res if live_res in valid_live_res else "320x320"

        self.query_one("#arena_show_final_only_chk").value = settings.get("arena_show_final_only", True)
