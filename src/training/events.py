# src/training/events.py
#
# Single source of truth for everything that travels over the multiprocessing
# queue between the trainer process and the FastAPI bridge.
#
# Rules:
#   - Every put() into metrics_queue must go through TrainingEvent.
#   - to_wire() serialises to a plain dict safe for json.dumps (numpy handled).
#   - Adding a new event type: add a Literal to EventType, construct here.

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Literal, Optional

# ── Types ─────────────────────────────────────────────────────────────────────

EventType = Literal[
    "metric",        # per-episode metric payload  (payload=full metrics dict)
    "log",           # structured log entry        (kind + message)
    "config",        # static run config           (payload=config dict)
    "run_name",      # resolved run folder name    (payload has run_name, preset_name)
    "run_finished",  # training ended              (no payload needed)
    "frame",         # live video frame            (payload=frame dict)
]

LogKind = Literal["episode", "summary", "system", "warn", "error"]


# ── Numpy-safe serialiser ─────────────────────────────────────────────────────

def _safe(v: Any) -> Any:
    """Recursively convert numpy/non-JSON types to JSON-safe Python primitives."""
    # Import lazily — this file is imported in the trainer subprocess
    try:
        import numpy as np
        if isinstance(v, np.integer):
            return int(v)
        if isinstance(v, np.floating):
            f = float(v)
            return None if (math.isnan(f) or math.isinf(f)) else f
        if isinstance(v, np.ndarray):
            return v.tolist()
        if isinstance(v, np.bool_):
            return bool(v)
    except ImportError:
        pass
    if isinstance(v, dict):
        return {k: _safe(vv) for k, vv in v.items()}
    if isinstance(v, (list, tuple)):
        return [_safe(i) for i in v]
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    return v


# ── Dataclass ─────────────────────────────────────────────────────────────────

@dataclass
class TrainingEvent:
    """
    Validated container for all events emitted by the trainer process.

    Usage:
        ev = TrainingEvent.metric(payload_dict)
        queue.put_nowait(ev.to_wire())
    """

    type:    EventType
    kind:    Optional[LogKind]  = None   # only for type="log"
    message: Optional[str]      = None   # only for type="log"
    ts:      str                 = field(default_factory=lambda: datetime.now().strftime("%H:%M:%S"))
    payload: Dict[str, Any]      = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.type == "log":
            if self.kind not in ("episode", "summary", "system", "warn", "error"):
                raise ValueError(f"Invalid log kind: {self.kind!r}")
            if not self.message:
                raise ValueError("Log events require a non-empty message")

    def to_wire(self) -> Dict[str, Any]:
        """
        Return a JSON-safe dict ready to put_nowait() into the queue.
        The FastAPI bridge calls this and json.dumps() the result.
        """
        d: Dict[str, Any] = {"type": self.type}
        if self.type == "log":
            d["kind"]    = self.kind
            d["message"] = self.message
            d["ts"]      = self.ts
        elif self.payload:
            d.update(_safe(self.payload))
        return d

    # ── Convenience constructors ───────────────────────────────────────────

    @classmethod
    def metric(cls, payload: Dict[str, Any]) -> "TrainingEvent":
        return cls(type="metric", payload=payload)

    @classmethod
    def log(cls, kind: LogKind, message: str) -> "TrainingEvent":
        return cls(type="log", kind=kind, message=message)

    @classmethod
    def config(cls, payload: Dict[str, Any]) -> "TrainingEvent":
        return cls(type="config", payload=payload)

    @classmethod
    def run_name(cls, run_name: str, preset_name: str) -> "TrainingEvent":
        return cls(type="run_name", payload={"run_name": run_name, "preset_name": preset_name})

    @classmethod
    def run_finished(cls) -> "TrainingEvent":
        return cls(type="run_finished")

    @classmethod
    def frame(cls, payload: Dict[str, Any]) -> "TrainingEvent":
        return cls(type="frame", payload=payload)
