import os
from pathlib import Path

# Configuration: Define what counts as WebUI Related
TARGET_FILES = [
    # ── Backend API (The Data Provider) ──
    "apps/rldeck/api/main.py",
    "apps/rldeck/api/routers/autopilot.py",
    "apps/rldeck/api/routers/health.py",
    "apps/rldeck/api/routers/llm.py",
    "apps/rldeck/api/routers/presets.py",
    "apps/rldeck/api/routers/runs.py",
    "apps/rldeck/api/routers/training.py",
    "apps/rldeck/api/services/autopilot_manager.py",
    "apps/rldeck/api/services/training_manager.py",
    "apps/rldeck/api/services/tensorboard_manager.py",
    "apps/rldeck/api/websockets/metrics_ws.py",
    "apps/rldeck/api/websockets/arena_ws.py",

    # ── Frontend Core ──
    "frontend/src/App.tsx",
    "frontend/src/main.tsx",
    "frontend/src/index.css",
    "frontend/vite.config.ts",
    "frontend/src/hooks/useMetricsSocket.ts",
    "frontend/src/hooks/useLayout.ts",
    "frontend/src/hooks/usePersistentState.ts",
    "frontend/src/hooks/useColumnResize.ts",
    "frontend/src/lib/utils.ts",
    "frontend/src/types/index.ts",

    # ── Frontend Components (Workshop) ──
    "frontend/src/components/workshop/WorkshopTab.tsx",
    "frontend/src/components/workshop/TrainingHeader.tsx",
    "frontend/src/components/workshop/KpiStrip.tsx",
    "frontend/src/components/workshop/MetricsPanel.tsx",
    "frontend/src/components/workshop/LogTerminal.tsx",
    "frontend/src/components/workshop/TuningPanel.tsx",
    "frontend/src/components/workshop/PresetManager.tsx",
    "frontend/src/components/workshop/RunGallery.tsx",
    "frontend/src/components/workshop/AutopilotPanel.tsx",
    "frontend/src/components/workshop/LiveVideoPanel.tsx",
    "frontend/src/components/workshop/RightKpiPanel.tsx",
    "frontend/src/components/workshop/AddParamsOverlay.tsx",

    # ── Frontend Components (Shared/Common) ──
    "frontend/src/components/LLMServerTab.tsx",
    "frontend/src/components/SettingsTab.tsx",
    "frontend/src/components/ConfirmDialog.tsx",
    "frontend/src/components/ConnectionStatus.tsx",
    "frontend/src/components/YamlEditor.tsx",
    "frontend/src/components/Tooltip.tsx"
]

OUTPUT_FILE = "webui_core.txt"

def collect_webui_files():
    print(f"🚀 Collecting WebUI related files into '{OUTPUT_FILE}'...")

    files_found = 0
    missing_files = []

    with open(OUTPUT_FILE, "w", encoding="utf-8") as outfile:
        # Header for the whole file
        outfile.write("RLDECK WEBUI CORE CONTEXT\n")
        outfile.write("=" * 80 + "\n\n")

        for filepath in TARGET_FILES:
            path = Path(filepath)
            if path.exists():
                print(f"  ✓ Adding: {filepath}")

                # File Header
                outfile.write(f"\n{'='*80}\n")
                outfile.write(f"FILE: {filepath}\n")
                outfile.write(f"{'='*80}\n")

                try:
                    with open(path, "r", encoding="utf-8") as infile:
                        content = infile.read()
                        outfile.write(content)
                        # Ensure there's a newline at the end of every file
                        if not content.endswith('\n'):
                            outfile.write("\n")
                except Exception as e:
                    outfile.write(f"\n[ERROR READING FILE: {e}]\n")

                outfile.write("\n")
                files_found += 1
            else:
                print(f"  ⚠ Missing: {filepath}")
                missing_files.append(filepath)

    print(f"\n✨ Done! Combined {files_found} WebUI files.")

    if missing_files:
        print(f"❌ {len(missing_files)} files were not found. Check the paths in the script.")

    print(f"📄 context saved to: {Path(OUTPUT_FILE).absolute()}")

if __name__ == "__main__":
    collect_webui_files()
