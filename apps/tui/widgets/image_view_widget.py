# apps/tui/widgets/image_view_widget.py
import asyncio
import cv2
from pathlib import Path
from typing import Optional
import numpy as np

from PIL import Image as PILImage, ImageOps
from textual_image.widget import Image as AutoImage
from textual.worker import Worker
from textual.widgets import Static


class ImageViewWidget(Static):
    """
    A widget that wraps textual-image to display game frames,
    including a specific fix for Sixel rendering.
    """
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        placeholder = PILImage.new("RGB", (320, 240), color="black")
        self._image_widget = AutoImage(image=placeholder)
        self._mounted = False

    def on_mount(self):
        """Mount the actual image widget when this container mounts."""
        if not self._mounted:
            self.mount(self._image_widget)
            self._mounted = True

    def update_frame(self, frame_array: np.ndarray) -> None:
        """
        Updates the displayed image from a NumPy array and applies necessary padding for centering.
        """
        if not isinstance(frame_array, np.ndarray):
            return
        try:
            img = PILImage.fromarray(frame_array)

            # FIX: Add programmatic centering logic to match the VideoPlaybackWidget.
            widget_width, widget_height = self.size.width, self.size.height
            if widget_width > 0 and widget_height > 0:
                # Assuming standard terminal character aspect ratio for sizing
                char_width, char_height = 9, 17
                available_width = widget_width * char_width
                available_height = widget_height * char_height

                # Pad the image to be centered within the available pixel area
                w, h = img.size
                pad_left = max(0, (available_width - w) // 2)
                pad_top = max(0, (available_height - h) // 2)
                pad_right = max(0, available_width - w - pad_left)
                pad_bottom = max(0, available_height - h - pad_top)

                padded_img = ImageOps.expand(img, border=(pad_left, pad_top, pad_right, pad_bottom), fill="black")
            else:
                 padded_img = img

            if self._mounted:
                self._image_widget.image = padded_img
        except Exception:
            pass


class VideoPlaybackWidget(Static):
    """
    A widget that plays video files using OpenCV and textual-image,
    with Sixel rendering fixes applied.
    """
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        placeholder = PILImage.new("RGB", (320, 240), color="black")
        self._image_widget = AutoImage(image=placeholder)
        self.cap: Optional[cv2.VideoCapture] = None
        self.playing = False
        self.playback_worker: Optional[Worker] = None
        self._mounted = False
        self.fps = 30.0

    def on_mount(self):
        if not self._mounted:
            self.mount(self._image_widget)
            self._mounted = True

    def start_playback(self, video_path: str, fps: Optional[float] = None):
        self.stop_playback()

        if not Path(video_path).exists():
            return

        self.cap = cv2.VideoCapture(str(video_path))
        if not self.cap.isOpened():
            return

        self.fps = fps or self.cap.get(cv2.CAP_PROP_FPS) or 30.0
        self.frame_delay = 1.0 / self.fps
        self.playing = True

        self.playback_worker = self.run_worker(self._play_video(), exclusive=False)

    def stop_playback(self):
        self.playing = False
        if self.playback_worker:
            self.playback_worker.cancel()
            self.playback_worker = None
        if self.cap:
            self.cap.release()
            self.cap = None

    async def _play_video(self):
        while self.playing and self.cap and self._mounted:
            success, frame = self.cap.read()
            if not success:
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                continue

            img = PILImage.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

            widget_width = self.size.width
            widget_height = self.size.height

            w, h = img.size

            if widget_width > 0 and widget_height > 0:
                char_width = 9
                char_height = 17

                available_width = widget_width * char_width
                available_height = widget_height * char_height

                center_pad_left = max(0, (available_width - w) // 2)
                center_pad_top = max(0, (available_height - h) // 2)
                center_pad_right = max(0, available_width - w - center_pad_left)
                center_pad_bottom = max(0, available_height - h - center_pad_top)

                padded_img = ImageOps.expand(
                    img,
                    border=(center_pad_left, center_pad_top, center_pad_right, center_pad_bottom),
                    fill="black"
                )
            else:
                padded_img = img

            self._image_widget.image = padded_img
            await asyncio.sleep(self.frame_delay)
