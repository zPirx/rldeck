#!/usr/bin/env python3
"""
combine_phase2.py
-----------------
Extracts the exact files needed for Phase 2 planning and dumps them
into a single readable text file: _combined_phase2.txt

Run from the project root:
    python combine_phase2.py
"""

from pathlib import Path

TARGET_FILES = [
    # API layer
    "apps/rldeck/api/main.py",
    "apps/rldeck/api/routers/training.py",
    "apps/rldeck/api/routers/presets.py",
    "apps/rldeck/api/routers/llm.py",
    "apps/rldeck/api/services/training_manager.py",
    "apps/rldeck/api/services/tensorboard_manager.py",
    "apps/rldeck/api/websockets/metrics_ws.py",
    "apps/rldeck/api/websockets/arena_ws.py",
    "apps/rldeck/api/templates/index.html",
    # CLI / entry points
    "apps/cli/main.py",
    # Training core
    "src/training/trainer.py",
    "src/training/session_builder.py",
    "src/training/metrics_manager.py",
    "src/training/base_trainer.py",
    "src/training/interactive_trainer.py",
    # Config / schema
    "src/config/schema.py",
    "src/config/manager.py",
    "src/core/config_schemas.py",
    "src/core/config_loader.py",
    "src/core/preset_manager.py",
    # pyproject
    "pyproject.toml",
]

SEPARATOR = "=" * 70


def main() -> None:
    root = Path.cwd()
    out  = root / "_combined_phase2.txt"

    if not (root / "pyproject.toml").exists():
        print("ERROR: run this from the project root (pyproject.toml not found)")
        return

    lines: list[str] = [
        "Phase 2 — Combined source extract",
        f"Project root: {root}",
        "",
    ]

    found, missing = [], []

    for rel in TARGET_FILES:
        path = root / rel
        if path.exists():
            found.append(rel)
            lines += [
                SEPARATOR,
                f"FILE: {rel}",
                SEPARATOR,
                path.read_text(encoding="utf-8", errors="replace"),
                "",
            ]
        else:
            missing.append(rel)

    if missing:
        lines += [
            SEPARATOR,
            "MISSING FILES (not found on disk):",
            SEPARATOR,
        ]
        for m in missing:
            lines.append(f"  {m}")
        lines.append("")

    out.write_text("\n".join(lines), encoding="utf-8")

    print(f"Written {len(found)} files → {out.name}")
    if missing:
        print(f"Skipped {len(missing)} missing files:")
        for m in missing:
            print(f"  {m}")


if __name__ == "__main__":
    main()
