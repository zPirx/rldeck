from fastapi import APIRouter
from src.config.schema import RunConfig

router = APIRouter(prefix="/api/schema", tags=["Schema"])

@router.get("/run-config")
def get_run_config_schema():
    return RunConfig.model_json_schema()
