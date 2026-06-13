# /src/training/frame_broadcaster.py

from __future__ import annotations
import base64
import logging
from typing import Any, Optional
import numpy as np
import time

logger = logging.getLogger(__name__)

class FrameBroadcaster:
    """
    Encodes numpy frames as JPEG and puts them on the frame queue.
    Includes 'Death Cam' logic: physically pauses the simulation thread
    on terminal states so the user can actually see the last frame.
    """

    def __init__(self, frame_queue, target_fps: int = 10):
        self._queue = frame_queue
        self._interval = 1.0 / target_fps
        self._last_sent: dict[int, float] = {}
        # Default freeze time in seconds
        

    def send_frame(
        self,
        frame: np.ndarray,
        env_idx: int = 0,
        score: float = 0.0,
        episode: int = 0,
        is_terminal: bool = False,
    ) -> bool:
        now = time.monotonic()
        last = self._last_sent.get(env_idx, 0.0)

        # Throttling: If not a terminal frame, enforce the normal FPS limit
        if not is_terminal and now - last < self._interval:
            return False

        try:
            import cv2
            h, w = frame.shape[:2]
            target_w = 200
            target_h = int(h * target_w / w)
            small = cv2.resize(frame, (target_w, target_h), interpolation=cv2.INTER_NEAREST)
            if len(small.shape) == 3 and small.shape[2] == 3:
                small = cv2.cvtColor(small, cv2.COLOR_RGB2BGR)
            _, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 75])
            b64 = base64.b64encode(buf.tobytes()).decode("ascii")
        except ImportError:
            try:
                from PIL import Image
                import io
                img = Image.fromarray(frame.astype(np.uint8))
                img = img.resize((200, int(frame.shape[0] * 200 / frame.shape[1])), Image.NEAREST)
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=75)
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            except Exception:
                return False
        except Exception:
            return False

        payload = {
            "type": "frame",
            "env_idx": env_idx,
            "score": float(score),
            "episode": episode,
            "frame": b64,
        }

        try:
            self._queue.put_nowait(payload)
        except Exception:
            # If queue is full, discard oldest and put newest
            try:
                self._queue.get_nowait()
                self._queue.put_nowait(payload)
            except Exception:
                return False

        self._last_sent[env_idx] = now

        return True

    def reset(self, env_idx: int = 0):
        self._last_sent.pop(env_idx, None)
