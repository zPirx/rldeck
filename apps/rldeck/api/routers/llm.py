# apps/rldeck/api/routers/llm.py
import os
import yaml
import time
import subprocess
import threading
import psutil
import time
from pathlib import Path
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, HTTPException, WebSocket
from pydantic import BaseModel

router = APIRouter(prefix="/api/llm", tags=["LLM"])

MODELS_DIR = Path("workspace/models")

# Global state for the running LLM server process
class ServerState:
    process: Optional[subprocess.Popen] = None
    start_time: Optional[float] = None
    logs: List[str] =[]
    log_read_index: int = 0

server_state = ServerState()

def get_llama_process():
    if server_state.process and server_state.process.poll() is None:
        return server_state.process, False
    for p in psutil.process_iter(['pid', 'name', 'cmdline', 'create_time']):
        try:
            if p.info['name'] == 'llama-server' or (p.info['cmdline'] and 'llama-server' in p.info['cmdline'][0]):
                return p, True
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass
    return None, False


class StartServerRequest(BaseModel):
    command: str
    work_dir: Optional[str] = None

def _read_logs():
    """Reads stdout from the llama.cpp server and stores it in memory."""
    if not server_state.process or not server_state.process.stdout:
        return
    while True:
        line = server_state.process.stdout.readline()
        if not line:
            break
        # Decode and append avoiding memory bloat
        server_state.logs.append(line.decode("utf-8", errors="replace").rstrip())
        if len(server_state.logs) > 50000:
            server_state.logs = server_state.logs[-50000:]

@router.get("/models")
async def get_models() -> List[Dict[str, Any]]:
    """Discovers and parses .yaml files from workspace/models/."""
    models =[]
    if not MODELS_DIR.exists():
        try:
            MODELS_DIR.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        return models

    for yaml_file in MODELS_DIR.glob("*.yaml"):
        try:
            with open(yaml_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                if data and "model_name" in data:
                    data["_filename"] = yaml_file.name
                    models.append(data)
        except Exception as e:
            print(f"Error loading model {yaml_file}: {e}")

    return models

@router.post("/models/save")
async def save_model(config: dict):
    """Saves updated default parameters back to the YAML file."""
    if not MODELS_DIR.exists():
        MODELS_DIR.mkdir(parents=True, exist_ok=True)

    filename = config.pop("_filename", None)
    if not filename:
        filename = f"{config.get('model_name', 'model').replace(' ', '_')}.yaml"

    filepath = MODELS_DIR / filename
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            yaml.dump(config, f, sort_keys=False)
        return {"ok": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/server/status")
async def get_server_status():
    p, is_orphan = get_llama_process()
    if p:
        uptime = time.time() - p.create_time() if is_orphan else (time.time() - server_state.start_time if server_state.start_time else 0)
        return {"running": True, "pid": p.pid, "uptime_s": int(uptime), "orphaned": is_orphan}
    return {"running": False, "pid": None, "uptime_s": None}

@router.get("/server/props")
async def get_server_props():
    """patch059: surface real n_ctx from llama.cpp /props for the context gauge
    denominator. Degrades to n_ctx=None when the server is down (no 500)."""
    import json
    import asyncio
    import urllib.request

    base = os.environ.get("RLDECK_LLAMA_URL", "http://localhost:8080")

    def _fetch():
        with urllib.request.urlopen(f"{base}/props", timeout=3) as r:
            return json.loads(r.read().decode("utf-8"))

    try:
        data = await asyncio.to_thread(_fetch)
    except Exception:
        return {"running": False, "n_ctx": None}
    gen = data.get("default_generation_settings", {}) or {}
    n_ctx = gen.get("n_ctx", data.get("n_ctx"))
    return {"running": True, "n_ctx": n_ctx}


@router.post("/server/start")
async def start_server(req: StartServerRequest):
    """Spawns the llama.cpp server and wires up the logging thread."""
    if server_state.process and server_state.process.poll() is None:
        raise HTTPException(status_code=400, detail="Server is already running.")

    try:
        work_dir = req.work_dir if req.work_dir else None
        if work_dir and not os.path.exists(work_dir):
            raise HTTPException(status_code=400, detail=f"Working directory does not exist: {work_dir}")

        server_state.logs =[]
        server_state.log_read_index = 0

        server_state.process = subprocess.Popen(
            req.command,
            shell=True,
            cwd=work_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT
        )
        server_state.start_time = time.time()

        t = threading.Thread(target=_read_logs, daemon=True)
        t.start()

        return {"pid": server_state.process.pid}
    except HTTPException:
        raise
    except Exception as e:
        server_state.process = None
        server_state.start_time = None
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/server/stop")
async def stop_server():
    p, is_orphan = get_llama_process()
    if p:
        try:
            p_obj = psutil.Process(p.pid)
            children = p_obj.children(recursive=True)
            for child in children:
                try: child.terminate()
                except psutil.NoSuchProcess: pass
            p_obj.terminate()
            _, alive = psutil.wait_procs(children + [p_obj], timeout=3)
            for survivor in alive:
                try: survivor.kill()
                except psutil.NoSuchProcess: pass
        except Exception:
            pass
    server_state.process = None
    server_state.start_time = None
    return {"ok": True}
@router.get("/server/logs")
async def get_server_logs():
    """Pulls only new stdout lines emitted by llama.cpp since the last check."""
    current_index = server_state.log_read_index
    new_lines = server_state.logs[current_index:]
    server_state.log_read_index = len(server_state.logs)
    return {"lines": new_lines}

@router.websocket("/autopilot")
async def autopilot_ws(websocket: WebSocket):
    """Stub for upcoming agentic tool-calling stream."""
    await websocket.accept()
    try:
        while True:
            await websocket.receive_text()
    except Exception:
        pass
