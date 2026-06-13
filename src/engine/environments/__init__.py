# src/engine/environments/__init__.py

# Package initializer


try:
    from .rust_bridge import RustSnakeEnvWrapper
    from src.core.component_registry import ENV_REGISTRY
    ENV_REGISTRY.register('rust_snake_v1', RustSnakeEnvWrapper)
except ImportError:
    pass
