# apps/tui/tabs/arena/live_view.py
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Static
import numpy as np
from typing import Dict, Any, Union, Optional

from ...widgets.image_view_widget import ImageViewWidget, VideoPlaybackWidget
from .ascii_renderer import AsciiGameRendererWidget

class LiveView(Vertical):
    """A widget to display live match frames or video playback."""

    def compose(self) -> ComposeResult:
        self.border_title = "Live View"
        with Vertical(id="game-renderer-container"):
            yield Static(id="game-renderer-placeholder")
        with Vertical(id="live-training-kpi-bar"):
            yield Static("Ep: N/A", id="kpi-ep-counter")
            yield Static("Avg Score (100): N/A", id="kpi-avg-score")
            yield Static("Score Δ: N/A", id="kpi-score-delta")
            yield Static("Best (Run): N/A", id="kpi-best-score")
            yield Static("Time Since Best: N/A", id="kpi-time-since-best")

    def get_renderer(self) -> Union[ImageViewWidget, VideoPlaybackWidget, AsciiGameRendererWidget, None]:
        """Safely gets the current renderer widget."""
        renderers = self.query("ImageViewWidget, VideoPlaybackWidget, AsciiGameRendererWidget")
        if renderers:
            return renderers.first()
        return None

    def update_frame(self, frame_data: Union[np.ndarray, Dict[str, Any]]):
        renderer = self.get_renderer()
        if renderer:
            renderer.update_frame(frame_data)

    def start_video_playback(self, video_path: str, fps: Optional[float] = None):
        renderer = self.get_renderer()
        if isinstance(renderer, VideoPlaybackWidget):
            renderer.start_playback(video_path, fps=fps)

    def stop_video_playback(self):
        renderer = self.get_renderer()
        if isinstance(renderer, VideoPlaybackWidget):
            renderer.stop_playback()
