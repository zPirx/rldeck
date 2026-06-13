"""
collect_rust_review.py

Concatenates all files needed for the Rust engine + Python bridge review
into a single file: ./rust_review.txt

Run from the project root (where rldeck_engine/ and src/ live):
    python collect_rust_review.py
"""

from pathlib import Path

FILES = [
    # --- Rust engine core ---
    "rldeck_engine/Cargo.toml",
    "rldeck_engine/src/lib.rs",
    "rldeck_engine/src/core/mod.rs",
    "rldeck_engine/src/core/bfs.rs",
    "rldeck_engine/src/core/grid.rs",
    "rldeck_engine/src/core/replay_buffer.rs",
    "rldeck_engine/src/core/n_step.rs",
    "rldeck_engine/src/features/mod.rs",

    # --- Rust snake game ---
    "rldeck_engine/src/games/mod.rs",
    "rldeck_engine/src/games/snake/mod.rs",
    "rldeck_engine/src/games/snake/config.rs",
    "rldeck_engine/src/games/snake/state.rs",
    "rldeck_engine/src/games/snake/single.rs",
    "rldeck_engine/src/games/snake/multi.rs",
    "rldeck_engine/src/games/snake/bfs.rs",

    # --- Rust Python bindings ---
    "rldeck_engine/src/python_bindings/mod.rs",
    "rldeck_engine/src/python_bindings/buffer_bindings.rs",
    "rldeck_engine/src/python_bindings/env_bindings.rs",

    # --- Python bridge and vec-env ---
    "src/engine/environments/rust_bridge.py",
    "src/training/vec_env/rust_vec_env_manager.py",
    "src/training/vec_env/shared_memory_arrays.py",
    "src/training/vec_env/vec_env_manager.py",
    "src/training/vec_env/vec_env_worker.py",
    "src/training/vec_env/vec_episode_runner.py",

    # --- Python replay buffer and n-step ---
    "src/core/replay_buffer.py",
    "src/core/n_step_transformer.py",

    # --- Training loop ---
    "src/training/off_policy_trainer.py",
    "src/training/episode_runner.py",
    "src/training/base_trainer.py",
]

OUT_FILE = Path("rust_review.txt")
SEPARATOR = "=" * 80


def main():
    project_root = Path(__file__).parent.resolve()
    collected = []
    missing = []
    chunks = []

    for rel in FILES:
        src = project_root / rel
        if not src.exists():
            missing.append(rel)
            continue

        content = src.read_text(encoding="utf-8", errors="replace")
        chunk = "\n".join([
            SEPARATOR,
            f"FILENAME: {src.name}",
            f"RELATIVE PATH: {rel}",
            SEPARATOR,
            "",
            content,
            "",
        ])
        chunks.append(chunk)
        collected.append(rel)

    out_path = project_root / OUT_FILE
    out_path.write_text("\n".join(chunks), encoding="utf-8")

    print(f"\n{'='*60}")
    print(f"  Output: {out_path}")
    print(f"  Size:   {out_path.stat().st_size / 1024:.1f} KB")
    print(f"{'='*60}")
    print(f"\n✓ Collected ({len(collected)}):")
    for f in collected:
        print(f"    {f}")

    if missing:
        print(f"\n✗ Not found ({len(missing)}) — skipped:")
        for f in missing:
            print(f"    {f}")

    print()


if __name__ == "__main__":
    main()
