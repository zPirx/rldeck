#!/usr/bin/env python3
"""004 - session_start.sh: expand KEY FILES to the real spine + fix the ruff summary line."""
import sys, pathlib, shutil

ROOT   = pathlib.Path(__file__).resolve().parent.parent
TARGET = ROOT / "session_start.sh"
BAKDIR = ROOT / "docs" / ".bak"
BAK    = BAKDIR / "session_start.sh.pre004.bak"

OLD_LIST = "  apps/rldeck/api/routers/autopilot.py ; do\n"
NEW_LIST = (
    "  apps/rldeck/api/routers/autopilot.py \\\n"
    "  pyproject.toml \\\n"
    "  src/core/component_registry.py src/core/preset_manager.py \\\n"
    "  src/utils/llm_tool_generator.py src/services/llm/preset_generator.py \\\n"
    "  src/training/base_trainer.py src/training/session_builder.py src/training/events.py \\\n"
    "  src/training/metrics_manager.py src/training/output_manager.py \\\n"
    "  apps/rldeck/api/main.py apps/rldeck/api/services/training_manager.py \\\n"
    "  apps/rldeck/api/websockets/metrics_ws.py \\\n"
    "  rldeck_engine/Cargo.toml rldeck_engine/src/lib.rs \\\n"
    "  frontend/src/App.tsx frontend/src/components/workshop/AutopilotPanel.tsx \\\n"
    "  frontend/package.json ; do\n"
)
OLD_RUFF = "$(ruff check src apps 2>/dev/null | tail -1)"
NEW_RUFF = "$(ruff check src apps 2>/dev/null | grep -m1 Found || echo clean)"

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "apply"
    if mode == "--revert":
        if BAK.exists():
            shutil.copy2(BAK, TARGET); print("\u21a9\ufe0f REVERTED session_start.sh from .bak")
        else:
            print("\u274c ABORT (nothing written): no .bak found")
        return
    if not TARGET.exists():
        print("\u274c ABORT (nothing written): session_start.sh not at repo root"); return
    text = TARGET.read_text(encoding="utf-8")
    if "frontend/package.json ; do" in text:
        print("\u274c ABORT (nothing written): already applied"); return
    nL, nR = text.count(OLD_LIST), text.count(OLD_RUFF)
    if nL != 1: print(f"\u274c ABORT (nothing written): list anchor {nL} != 1 (cat -A the for-loop)"); return
    if nR != 1: print(f"\u274c ABORT (nothing written): ruff anchor {nR} != 1"); return
    if mode == "--dry-run":
        print("\U0001f50d DRY RUN OK (list anchor x1, ruff anchor x1)"); return
    BAKDIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TARGET, BAK)
    TARGET.write_text(text.replace(OLD_LIST, NEW_LIST, 1).replace(OLD_RUFF, NEW_RUFF, 1), encoding="utf-8")
    print("\u2705 APPLIED session_start.sh (KEY FILES expanded; ruff summary fixed; .bak at docs/.bak/)")

if __name__ == "__main__":
    main()
