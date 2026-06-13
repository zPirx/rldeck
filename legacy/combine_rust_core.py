"""
collect_rust_review_files.py

Copies all files needed for the Rust engine + Python bridge review
into a single flat folder: ./rust_review/

Run from the project root (where rldeck_engine/ and src/ live):
    python collect_rust_review_files.py

Each file is renamed to include its original sub-path so there are
no name collisions and the origin is obvious at a glance.
Example: rldeck_engine/src/core/bfs.rs -> rust_review/engine.core.bfs.rs
"""

import shutil
from pathlib import Path

# ---------------------------------------------------------------------------
# Files to collect
# ---------------------------------------------------------------------------
FILES = [
    # --- Rust engine core ---
    "rldeck_engine/src/lib.rs",
    "rldeck_engine/src/core/bfs.rs",
    "rldeck_engine/src/core/grid.rs",
    "rldeck_engine/src/core/replay_buffer.rs",
    "rldeck_engine/src/core/n_step.rs",
    "rldeck_engine/src/core/mod.rs",
    "rldeck_engine/src/features/mod.rs",

    # --- Rust snake game ---
    "rldeck_engine/src/games/snake/single.rs",
    "rldeck_engine/src/games/snake/state.rs",
    "rldeck_engine/src/games/snake/bfs.rs",
    "rldeck_engine/src/games/snake/config.rs",
    "rldeck_engine/src/games/snake/multi.rs",
    "rldeck_engine/src/games/snake/mod.rs",
    "rldeck_engine/src/games/mod.rs",

    # --- Rust Python bindings ---
    "rldeck_engine/src/python_bindings/buffer_bindings.rs",
    "rldeck_engine/src/python_bindings/env_bindings.rs",
    "rldeck_engine/src/python_bindings/mod.rs",

    # --- Cargo manifest ---
    "rldeck_engine/Cargo.toml",

    # --- Python bridge and vec-env ---
    "src/engine/environments/rust_bridge.py",
    "src/training/vec_env/rust_vec_env_manager.py",
    "src/training/vec_env/shared_memory_arrays.py",
    "src/training/vec_env/vec_env_manager.py",
    "src/training/vec_env/vec_env_worker.py",
    "src/training/vec_env/vec_episode_runner.py",

    # --- Python replay buffer and n-step (to compare with Rust equivalents) ---
    "src/core/replay_buffer.py",
    "src/core/n_step_transformer.py",

    # --- Training loop (to see how Rust and Python interact end-to-end) ---
    "src/training/off_policy_trainer.py",
    "src/training/episode_runner.py",
    "src/training/base_trainer.py",
]

# ---------------------------------------------------------------------------
# Output folder
# ---------------------------------------------------------------------------
OUT_DIR = Path("rust_review")


def path_to_flat_name(rel_path: str) -> str:
    """
    Converts a relative path to a flat filename by replacing separators with dots.
    rldeck_engine/src/core/bfs.rs  ->  engine.core.bfs.rs
    src/training/vec_env/rust_vec_env_manager.py  ->  training.vec_env.rust_vec_env_manager.py

    Strips leading 'rldeck_engine/src/', 'rldeck_engine/', and 'src/' prefixes
    so the names stay concise.
    """
    p = rel_path
    for prefix in ("rldeck_engine/src/", "rldeck_engine/", "src/"):
        if p.startswith(prefix):
            p = p[len(prefix):]
            break
    return p.replace("/", ".")


def main():
    project_root = Path(__file__).parent.resolve()
    out_dir = project_root / OUT_DIR
    out_dir.mkdir(exist_ok=True)

    collected = []
    missing = []

    for rel in FILES:
        src = project_root / rel
        if not src.exists():
            missing.append(rel)
            continue

        dest_name = path_to_flat_name(rel)
        dest = out_dir / dest_name
        shutil.copy2(src, dest)
        collected.append((rel, dest_name))

    # --- Report ---
    print(f"\n{'='*60}")
    print(f"  Rust review files collected → {out_dir}")
    print(f"{'='*60}")
    print(f"\n✓ Collected ({len(collected)}):")
    for src_rel, dest_name in collected:
        print(f"    {src_rel}")
        print(f"      → {dest_name}")

    if missing:
        print(f"\n✗ Not found ({len(missing)}) — skipped:")
        for m in missing:
            print(f"    {m}")
        print("\n  These may not exist yet or the path may differ.")
        print("  Check the filenames and re-run if needed.")

    print(f"\nTotal files in {OUT_DIR}/: {len(list(out_dir.iterdir()))}")
    print()


if __name__ == "__main__":
    main()
