# src/training/trainer.py
#
# Phase 2 change
# --------------
# Added `QueueMetricsBroadcaster` — drops into the same call sites as the
# old `MetricsBroadcaster` (UDP) but puts structured dicts into a
# multiprocessing.Queue instead of sending UDP datagrams.
#
# The old `MetricsBroadcaster` is kept for backward compatibility with any
# TUI code that still uses it, but session_builder.py now instantiates
# `QueueMetricsBroadcaster` when a queue is available.

import socket
import json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class MetricsBroadcaster:
    """
    Legacy UDP broadcaster — kept for TUI / external plotter compatibility.
    New code should use QueueMetricsBroadcaster instead.
    """

    def __init__(self, port: int):
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setblocking(False)

    def send(self, data: Dict[str, Any]) -> None:
        try:
            from src.utils.general_utils import robust_json_encoder
            message = json.dumps(data, default=robust_json_encoder).encode("utf-8")
            self.sock.sendto(message, ("127.0.0.1", self.port))
        except Exception:
            pass


class QueueMetricsBroadcaster:
    """
    Phase 2 metrics broadcaster.

    Puts structured metric dicts into a multiprocessing.Queue so the FastAPI
    process can read them and push them over a WebSocket — zero UDP, zero
    polling, no data loss on fast episodes.

    Drop-in replacement for MetricsBroadcaster: same `.send(data)` API.

    The queue is passed in from `_run_trainer_process` in training_manager.py,
    which receives it as a constructor argument from `TrainingSessionBuilder`.
    """

    def __init__(self, queue) -> None:
        self._queue = queue
        self._dropped = 0

    def send(self, data: Dict[str, Any]) -> None:
        """
        Put a metric payload onto the queue.
        """
        try:
            # FIX: Put "type": "metrics" first so that if `data` already contains
            # a "type" (like "config" or "logs"), it correctly takes precedence.
            self._queue.put_nowait({"type": "metrics", **data})
        except Exception:
            self._dropped += 1
            if self._dropped % 100 == 1:
                logger.warning(
                    "QueueMetricsBroadcaster: dropped %d metrics (queue full?)",
                    self._dropped,
                )
