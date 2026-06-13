# apps/rldeck/api/routers/sounds.py
#
# Manages the user soundbase at data/user_config/sounds/.
# Endpoints:
#   GET    /api/sounds              list available sound files
#   POST   /api/sounds/upload       upload a file from disk (multipart)
#   POST   /api/sounds/download     download a file from a URL
#   DELETE /api/sounds/{filename}   remove a file

import shutil
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel

router = APIRouter(prefix="/api/sounds", tags=["Sounds"])

SOUNDS_DIR = Path("data/user_config/sounds")
ALLOWED_EXTENSIONS = {".mp3", ".wav", ".ogg", ".m4a", ".flac"}


def _ensure_dir():
    SOUNDS_DIR.mkdir(parents=True, exist_ok=True)


@router.get("")
async def list_sounds():
    """List all sound files in the user soundbase."""
    _ensure_dir()
    files = []
    for f in sorted(SOUNDS_DIR.iterdir()):
        if f.suffix.lower() in ALLOWED_EXTENSIONS:
            files.append({
                "name":     f.name,
                "path":     str(f),
                "api_path": f"/api/sounds/file/{f.name}",
                "size_kb":  round(f.stat().st_size / 1024, 1),
            })
    return {"files": files, "count": len(files)}


@router.get("/file/{filename}")
async def serve_sound(filename: str):
    """Serve a sound file for playback."""
    _ensure_dir()
    path = SOUNDS_DIR / filename
    if not path.exists() or path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=404, detail=f"Sound file not found: {filename}")
    return FileResponse(path)


@router.post("/upload")
async def upload_sound(file: UploadFile = File(...)):
    """Upload a sound file from the user's disk."""
    _ensure_dir()
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")
    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format: {suffix}. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    dest = SOUNDS_DIR / file.filename
    try:
        with open(dest, "wb") as f:
            shutil.copyfileobj(file.file, f)
        return {"ok": True, "name": file.filename, "path": str(dest)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class DownloadRequest(BaseModel):
    url: str
    filename: Optional[str] = None


@router.post("/download")
async def download_sound(req: DownloadRequest):
    """Download a sound file from a URL into the soundbase."""
    import httpx
    _ensure_dir()

    filename = req.filename or req.url.split("/")[-1].split("?")[0]
    if not filename or Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot determine a valid filename from URL. "
                   f"Provide filename explicitly. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    dest = SOUNDS_DIR / filename
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(req.url)
            resp.raise_for_status()
            dest.write_bytes(resp.content)
        return {"ok": True, "name": filename, "path": str(dest)}
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=502, detail=f"Download failed: {e}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{filename}")
async def delete_sound(filename: str):
    """Remove a sound file from the soundbase."""
    _ensure_dir()
    path = SOUNDS_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Not found: {filename}")
    try:
        path.unlink()
        return {"ok": True, "deleted": filename}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
