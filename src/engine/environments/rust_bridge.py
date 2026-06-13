# src/engine/environments/rust_bridge.py
#
# Thin adapter between the Python training stack and the Rust engine crate.
#
# The only thing that changed from the old rust_snake_engine bridge:
#   • Module name:  rust_snake_engine  →  rldeck_engine
#   • Class names:  unchanged (RustSnakeSingleEnv / RustSnakeMultiEnv)
#
# All callers in the codebase import from this module, so swapping the
# underlying crate name is a one-file change.

from __future__ import annotations

try:
    from rldeck_engine import (  # type: ignore[import]
        RustSnakeSingleEnv,
        RustSnakeMultiEnv,
        SnakeStateCapsule,
        RustPERBuffer,
        RustNStepBuffer,
        RustVecEnv,
    )
    RUST_ENGINE_AVAILABLE = True
except ImportError as _err:
    RUST_ENGINE_AVAILABLE = False
    _IMPORT_ERROR = _err

    # Sentinel classes so the rest of the codebase can test availability
    # without try/except everywhere.
    class RustSnakeSingleEnv:  # type: ignore[no-redef]
        def __init__(self, *a, **kw):
            raise RuntimeError(
                "rldeck_engine Rust extension is not compiled. "
                f"Run `maturin develop --release` in the rldeck_engine/ directory. "
                f"Original error: {_IMPORT_ERROR}"
            )

    class RustSnakeMultiEnv:  # type: ignore[no-redef]
        def __init__(self, *a, **kw):
            raise RuntimeError(
                "rldeck_engine Rust extension is not compiled. "
                f"Run `maturin develop --release` in the rldeck_engine/ directory. "
                f"Original error: {_IMPORT_ERROR}"
            )

    class SnakeStateCapsule:  # type: ignore[no-redef]
        pass

    class RustPERBuffer:  # type: ignore[no-redef]
        def __init__(self, *a, **kw):
            raise RuntimeError("rldeck_engine not compiled.")

    class RustNStepBuffer:  # type: ignore[no-redef]
        def __init__(self, *a, **kw):
            raise RuntimeError("rldeck_engine not compiled.")

    class RustVecEnv:  # type: ignore[no-redef]
        def __init__(self, *a, **kw):
            raise RuntimeError("rldeck_engine not compiled.")


def assert_rust_available() -> None:
    """Raise a clear error if the crate isn't compiled yet."""
    if not RUST_ENGINE_AVAILABLE:
        raise RuntimeError(
            "rldeck_engine Rust extension is not available. "
            "Build it with:\n\n"
            "  cd rldeck_engine && maturin develop --release\n"
        )


__all__ = [
    "RUST_ENGINE_AVAILABLE",
    "RustSnakeSingleEnv",
    "RustSnakeMultiEnv",
    "SnakeStateCapsule",
    "RustPERBuffer",
    "RustNStepBuffer",
    "RustVecEnv",
    "assert_rust_available",
]
