# apps/rldeck/api/routers/health.py
#
# Simple health endpoint polled by the frontend when the WebSocket is down.
# Lets the UI distinguish "backend offline" from "training not started".

from fastapi import APIRouter
from typing import Any, Dict

router = APIRouter(prefix="/api", tags=["Health"])


@router.get("/health")
async def health() -> Dict[str, Any]:
    """
    Returns the current backend health state.

    Fields:
        ok            — always True when this endpoint is reachable
        trainer       — "running" | "idle"
        pid           — trainer subprocess PID or null
        ws_clients    — number of currently connected WebSocket clients
        active_run    — resolved run folder name or null
        preset_name   — active preset name or null
    """
    from apps.rldeck.api.services.training_manager import training_manager
    from apps.rldeck.api.websockets.metrics_ws import metrics_manager

    status = training_manager.get_status()
    return {
        "ok":          True,
        "trainer":     status.get("status", "idle"),
        "pid":         status.get("pid"),
        "ws_clients":  metrics_manager.count,
        "active_run":  status.get("active_run"),
        "preset_name": status.get("preset_name"),
    }
