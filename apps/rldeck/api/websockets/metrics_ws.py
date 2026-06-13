# apps/rldeck/api/websockets/metrics_ws.py
#
# Phase 2: replaces the stub with real metric streaming.
#
# Architecture
# ------------
# The FastAPI process runs an asyncio background task (`metrics_bridge_task`)
# that polls `training_manager.get_new_metrics()` every 250 ms and broadcasts
# each payload to all connected WebSocket clients.
#
# Connection lifecycle
# --------------------
# 1. Client connects → immediately receives current status snapshot + cached config.
# 2. Every 250 ms → any queued metric payloads are pushed.
# 3. Every 5 s (if idle) → heartbeat {"type": "heartbeat"} keeps the
#    connection alive through proxies.
# 4. On disconnect → client is silently removed from the set.
#
# Key fix: `_last_config` caches the most recent "config" message so that
# late-joining clients (browser connects after training starts) still receive
# the config needed to populate Live Tuning values.

import asyncio
import json
from src.utils.general_utils import robust_json_encoder
import logging
import time
from typing import Optional, Set

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState

from apps.rldeck.api.services.training_manager import training_manager

logger = logging.getLogger(__name__)
router = APIRouter()

POLL_INTERVAL   = 0.25   # seconds between queue drains
HEARTBEAT_EVERY = 5.0    # seconds between heartbeats when idle

# ── Cached state for late-joining clients ─────────────────────────────────────
# Stores the last "config" message so new WS connections receive it immediately.
_last_config: Optional[dict] = None

# Stores the last status tuple to suppress redundant broadcasts.
_last_status_key: Optional[tuple] = None


class ConnectionManager:
    """Thread-safe set of active WebSocket connections."""

    def __init__(self) -> None:
        self._clients: Set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)
        logger.debug("Metrics WS client connected (%d total)", len(self._clients))

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)
        logger.debug("Metrics WS client disconnected (%d remain)", len(self._clients))

    async def broadcast(self, payload: dict) -> None:
        """Send to all connected clients; silently drop dead connections."""
        if not self._clients:
            return
        try:
            message = json.dumps(payload, default=robust_json_encoder)
        except Exception as e:
            logger.error(f"Failed to serialize broadcast payload: {e}")
            return

        dead: Set[WebSocket] = set()
        for ws in list(self._clients):
            try:
                if ws.client_state == WebSocketState.CONNECTED:
                    await ws.send_text(message)
            except Exception:
                dead.add(ws)
        self._clients -= dead

    async def send_one(self, ws: WebSocket, payload: dict) -> None:
        """Send a message to a single client."""
        try:
            if ws.client_state == WebSocketState.CONNECTED:
                await ws.send_text(json.dumps(payload))
        except Exception:
            self.disconnect(ws)

    @property
    def count(self) -> int:
        return len(self._clients)


# Module-level singleton — imported by main.py
metrics_manager = ConnectionManager()


async def metrics_bridge_task() -> None:
    """
    Long-running asyncio task started by the FastAPI lifespan handler.

    Drains the training_manager metrics queue and broadcasts to all clients.
    Caches config messages so late-joining clients receive them on connect.
    """
    global _last_config, _last_status_key

    logger.info("Metrics bridge task started.")
    last_activity = time.monotonic()

    while True:
        await asyncio.sleep(POLL_INTERVAL)

        # ── Drain metric payloads ─────────────────────────────────────────
        payloads = training_manager.get_new_metrics()
        if payloads:
            last_activity = time.monotonic()
            batch = []
            for payload in payloads:
                msg_type = payload.get("type")

                # run_name: update active_run_name in manager, mark resolved,
                # then broadcast a status update with the real name + preset
                if msg_type == "run_name":
                    run_name    = payload.get("run_name", training_manager._active_run_name)
                    preset_name = payload.get("preset_name", training_manager._active_preset_name)
                    training_manager._active_run_name    = run_name
                    training_manager._active_preset_name = preset_name
                    training_manager._run_name_resolved  = True
                    # Broadcast updated status immediately so gallery can show
                    # the real run name without waiting for next poll cycle
                    status_payload = {"type": "status", **training_manager.get_status()}
                    await metrics_manager.broadcast(status_payload)
                    _last_status_key = _status_key(training_manager.get_status())
                    continue

                # config: cache it so late-joining clients receive it
                if msg_type == "config":
                    _last_config = payload
                    await metrics_manager.broadcast(payload)
                    continue

                # run_finished: clear cached config, broadcast idle status
                if msg_type == "run_finished":
                    _last_config = None
                    finished_run_name = training_manager._active_run_name
                    training_manager._active_run_name   = None
                    training_manager._active_preset_name = None
                    await metrics_manager.broadcast({"type": "status", **training_manager.get_status()})
                    _last_status_key = _status_key(training_manager.get_status())
                    # Notify autopilot manager so it can continue agentic goals
                    if finished_run_name:
                        try:
                            from apps.rldeck.api.routers.autopilot import get_manager
                            get_manager().feed_event(f"run_finished: {finished_run_name}")
                        except Exception:
                            pass
                    continue

                batch.append(payload)

            if batch:
                await metrics_manager.broadcast({"type": "batch", "items": batch})

        # ── Drain log lines ───────────────────────────────────────────────
        # Items may be structured dicts {"type":"log", ...} or legacy strings.
        log_items = training_manager.get_new_logs()
        if log_items:
            last_activity = time.monotonic()
            legacy: list = []
            text_for_autopilot: list = []
            for item in log_items:
                if isinstance(item, dict) and item.get("type") == "log":
                    await metrics_manager.broadcast(item)
                    text_for_autopilot.append(item.get("message", ""))
                else:
                    legacy.append(item)
                    text_for_autopilot.append(str(item))
            if legacy:
                await metrics_manager.broadcast({"type": "logs", "lines": legacy})
            # Feed autopilot log buffer so get_training_log works
            if text_for_autopilot:
                try:
                    from apps.rldeck.api.routers.autopilot import get_manager
                    get_manager().feed_log_lines(text_for_autopilot)
                except Exception:
                    pass

        # Aggressive UI Protection: Only broadcast at ~20Hz max to keep the WebUI responsive
        # (Aggregates high-speed training metrics so the browser doesn't choke)
        await asyncio.sleep(0.05)

        # ── Status broadcast — only when (active_run, is_running) changes ─
        current_status = training_manager.get_status()
        key = _status_key(current_status)
        if key != _last_status_key:
            _last_status_key = key
            await metrics_manager.broadcast({"type": "status", **current_status})

        # ── Heartbeat when idle ───────────────────────────────────────────
        if (
            metrics_manager.count > 0
            and time.monotonic() - last_activity > HEARTBEAT_EVERY
        ):
            await metrics_manager.broadcast({"type": "heartbeat"})
            last_activity = time.monotonic()


def _status_key(status: dict) -> tuple:
    """Stable comparison key for status dedup."""
    return (status.get("active_run"), status.get("status"))


@router.websocket("/ws/metrics")
async def metrics_websocket(websocket: WebSocket) -> None:
    """
    WebSocket endpoint consumed by the React dashboard.

    On connect: immediately sends current status + cached config (if any),
    so the Live Tuning panel populates even when connecting mid-run.
    """
    await metrics_manager.connect(websocket)

    try:
        # 1. Send current status snapshot
        await metrics_manager.send_one(
            websocket,
            {"type": "status", **training_manager.get_status()}
        )
        # 2. Replay last config so Live Tuning populates for late joiners
        if _last_config is not None:
            await metrics_manager.send_one(websocket, _last_config)
    except Exception:
        metrics_manager.disconnect(websocket)
        return

    try:
        while True:
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
            except asyncio.TimeoutError:
                continue
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.debug("Metrics WS error: %s", e)
    finally:
        metrics_manager.disconnect(websocket)


# ── Frame streaming ────────────────────────────────────────────────────────────

import multiprocessing as _mp
_frame_queue: "_mp.Queue | None" = None


def get_frame_queue() -> "_mp.Queue":
    """Shared multiprocessing Queue for live video frames from trainer."""
    global _frame_queue
    if _frame_queue is None:
        _frame_queue = _mp.Queue(maxsize=15)
    return _frame_queue


async def frame_bridge_task():
    """
    Background asyncio task: drains frame_queue → broadcasts to WebSocket clients.
    Targets ~15fps. Drops frames if queue is full rather than blocking.
    Each payload: {"type": "frame", "env_idx": int, "score": float,
                   "episode": int, "frame": "<base64 jpeg>"}
    """
    q = get_frame_queue()
    while True:
        await asyncio.sleep(0.067)   # poll every 67ms ≈ 15fps ceiling
        drained = 0
        while drained < 4:
            try:
                frame_data = q.get_nowait()
                await metrics_manager.broadcast(frame_data)
                drained += 1
            except Exception:
                break
