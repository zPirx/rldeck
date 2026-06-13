import os
import json
from pathlib import Path
from typing import Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/layouts", tags=["Layouts"])

LAYOUTS_DIR = Path("data/user_config/webui_layout")

class LayoutData(BaseModel):
    layout: Dict[str, Any]

@router.get("")
async def get_layouts():
    os.makedirs(LAYOUTS_DIR, exist_ok=True)
    layouts = {}
    for f in LAYOUTS_DIR.glob("*.json"):
        try:
            with open(f, "r", encoding="utf-8") as file:
                layouts[f.stem] = json.load(file)
        except Exception:
            pass
    return layouts

@router.post("/{name}")
async def save_layout(name: str, data: LayoutData):
    os.makedirs(LAYOUTS_DIR, exist_ok=True)
    filepath = LAYOUTS_DIR / f"{name}.json"
    try:
        with open(filepath, "w", encoding="utf-8") as file:
            json.dump(data.layout, file, indent=2)
        return {"status": "saved", "name": name}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{name}")
async def delete_layout(name: str):
    filepath = LAYOUTS_DIR / f"{name}.json"
    if filepath.exists():
        try:
            filepath.unlink()
            return {"status": "deleted", "name": name}
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    return {"status": "not_found"}
