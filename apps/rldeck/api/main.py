# apps/rldeck/api/main.py
#
# Fix: both metrics_bridge_task AND frame_bridge_task are started in lifespan.
# Added: autopilot router + AutopilotManager initialization.
# Everything else is identical to the previously working version.

import asyncio
import os
from contextlib import asynccontextmanager

# 193b: point agentkern at rldeck's store (H4 db seam)
from pathlib import Path as _P
os.environ.setdefault("AGENTKERN_DB_PATH",
    str(_P(__file__).resolve().parents[3] / "data/db/autopilot_store.db"))

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from apps.rldeck.api.routers import training, settings, presets, llm, runs, health, layouts
from apps.rldeck.api.routers.sounds import router as sounds_router
from apps.rldeck.api.routers.autopilot import router as autopilot_router, init_autopilot_manager
from apps.rldeck.api.websockets import metrics_ws, arena_ws
from apps.rldeck.api.services.tensorboard_manager import tb_manager
from apps.rldeck.api.services.training_manager import training_manager
from apps.rldeck.api.websockets.metrics_ws import metrics_bridge_task, frame_bridge_task


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Init autopilot manager before anything else starts
    init_autopilot_manager(training_manager)

    tb_manager.start()
    if training.GPU_HINT:
        print("[rldeck] " + training.GPU_HINT, flush=True)

    # Start BOTH bridge tasks — metrics_bridge_task handles metrics + logs,
    # frame_bridge_task handles live video frames. Both are required.
    bridge       = asyncio.create_task(metrics_bridge_task())
    frame_bridge = asyncio.create_task(frame_bridge_task())

    yield

    bridge.cancel()
    frame_bridge.cancel()
    for task in (bridge, frame_bridge):
        try:
            await task
        except asyncio.CancelledError:
            pass
    tb_manager.stop()


app = FastAPI(title="RLDeck API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static file mounts — exactly once each
output_path = os.path.abspath("output")
os.makedirs(output_path, exist_ok=True)
app.mount("/output", StaticFiles(directory=output_path), name="output")

temp_path = os.path.abspath("data/temp")
os.makedirs(temp_path, exist_ok=True)
app.mount("/live", StaticFiles(directory=temp_path), name="live")

# Routers
app.include_router(training.router)
app.include_router(runs.router)
app.include_router(presets.router)
app.include_router(llm.router)
app.include_router(autopilot_router)
app.include_router(health.router)
app.include_router(layouts.router)
app.include_router(settings.router)
app.include_router(sounds_router)
app.include_router(metrics_ws.router)
app.include_router(arena_ws.router)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def dashboard():
    template_path = os.path.join(
        os.path.dirname(__file__), "templates", "index.html"
    )
    with open(template_path, "r") as f:
        return f.read()


if __name__ == "__main__":
    uvicorn.run(
        "apps.rldeck.api.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        reload_excludes=[
            "fix*.py", "*.json", "*.md", "*.txt", "*.log", 
            "fix*.py", "*.json", "*.md", "*.txt", "*.log", 
            "fix.py", "verify_noisy_nets.py", "copy_core_files_to_folder.py",
            "copy_core_files_to_txt.py", "*.bak", "backups/*",
            "output/*", "data/*", "workspace/*", "rl_core_files/*",
        ],
        reload_dirs=["apps", "src", "configs"],
        access_log=False,
    )
