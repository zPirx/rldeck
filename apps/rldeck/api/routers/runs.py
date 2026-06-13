# apps/rldeck/api/routers/runs.py
"""
Run management API — replaces TUI workspace_tab + run_browser_tab functionality.
Data source: MetadataManager (SQLite) + summary_final.json enrichment.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from src.utils.metadata_manager import MetadataManager

router = APIRouter(prefix="/api/runs", tags=["Runs"])

# ── Helpers ────────────────────────────────────────────────────────────────────

def _enrich_run(row: Dict[str, Any]) -> Dict[str, Any]:
    """Add algorithm, duration, and episode_count from disk files."""
    run = dict(row)

    # Surface new_name as the display name when available (post-refactor runs)
    if run.get("new_name"):
        run["display_preset_name"] = run["new_name"]
    else:
        # Strip path prefix for old runs (e.g. "snake/single/ddqn_per_canonical_v1" → "ddqn_per_canonical_v1")
        raw = run.get("preset_name", "") or ""
        run["display_preset_name"] = raw.split("/")[-1] if "/" in raw else raw

    # Parse tags_json into a list for the frontend
    import json as _json
    try:
        run["tags"] = _json.loads(run.get("tags_json") or "[]")
    except Exception:
        run["tags"] = []

    # Validity defaults to suspect for pre-refactor runs
    run.setdefault("validity", "suspect")

    # Duration from timestamps
    ts_start = run.get("timestamp_start")
    ts_end = run.get("timestamp_end")
    if ts_start and ts_end:
        run["duration_seconds"] = int(ts_end - ts_start)
        m, s = divmod(run["duration_seconds"], 60)
        h, m = divmod(m, 60)
        run["duration_str"] = f"{h}h {m:02d}m" if h else f"{m}m {s:02d}s"
    else:
        run["duration_seconds"] = None
        run["duration_str"] = "N/A"

    # Enrich from summary_final.json
    output_path = run.get("output_path")
    if output_path:
        summary_path = Path(output_path) / "summary_final.json"
        if summary_path.exists():
            try:
                summary = json.loads(summary_path.read_text())
                cfg = summary.get("configuration_used", {}).get("full_run_config", {})
                results = summary.get("results_summary", {})
                run_info = summary.get("run_info", {})

                run["algorithm"] = cfg.get("agent", {}).get("algorithm", "unknown")
                run["grid_size"] = cfg.get("game_setup", {}).get("grid_size", "N/A")
                run["episode_count"] = results.get("total_episodes_completed", 0)
                run["total_env_steps"] = run.get("total_env_steps") or results.get("total_env_steps", 0)
                run["termination_code"] = run_info.get("final_termination_code", run.get("termination_reason"))
                # Termination counts for death ratio
                tc = results.get("termination_counts", {})
                run["termination_counts"] = tc
                total_eps = sum(tc.values()) or 1
                run["death_ratio"] = {
                    k: round(v / total_eps * 100, 1)
                    for k, v in tc.items()
                }

                # Fetch sparkline data directly in enrich step
                episodes = summary.get("episode_data",[])
                if not episodes:
                    intervals = summary.get("interval_summaries", summary.get("results_summary", {}).get("interval_summaries", []))
                    scores =[iv.get("avg_score", 0) for iv in intervals if iv]
                else:
                    scores =[ep.get("score", ep.get("score_agent0", 0)) for ep in episodes]

                if scores:
                    if len(scores) > 60:
                        step = len(scores) / 60
                        scores =[scores[int(i * step)] for i in range(60)]
                    run["sparkline"] =[round(float(s), 3) for s in scores]
                else:
                    run["sparkline"] =[]
            except Exception:
                pass

    # >>> conflict_enrichment_v1
    try:
        import json as _json_c
        raw = run.get("conflicts_json") or "[]"
        run["conflicts"] = _json_c.loads(raw) if raw else []
    except Exception:
        run["conflicts"] = []

    try:
        from src.utils.conflict_evaluator import summarize_conflicts
        run["conflict_summary"] = summarize_conflicts(run["conflicts"])
    except Exception:
        run["conflict_summary"] = ""
    # <<< conflict_enrichment_v1

    # Defaults for missing enrichment
    run.setdefault("algorithm", "unknown")
    run.setdefault("grid_size", "N/A")
    run.setdefault("episode_count", 0)
    run.setdefault("termination_counts", {})
    run.setdefault("death_ratio", {})
    run.setdefault("termination_code", run.get("termination_reason", "unknown"))

    return run


def _get_sparkline(output_path: str, n_points: int = 60) -> List[float]:
    """Extract score sparkline from summary episode data."""
    summary_path = Path(output_path) / "summary_final.json"
    if not summary_path.exists():
        return []
    try:
        summary = json.loads(summary_path.read_text())
        episodes = summary.get("episode_data", [])
        if not episodes:
            # Fallback to interval summaries
            intervals = summary.get("results_summary", {}).get("interval_summaries", [])
            scores = [iv.get("avg_score", 0) for iv in intervals if iv]
        else:
            scores = [ep.get("score", ep.get("score_agent0", 0)) for ep in episodes]

        if not scores:
            return []
        # Downsample to n_points
        if len(scores) > n_points:
            step = len(scores) / n_points
            scores = [scores[int(i * step)] for i in range(n_points)]
        return [round(float(s), 3) for s in scores]
    except Exception:
        return []


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.get("")
async def list_runs(
    q: str = Query("", description="Search run_id or preset_name"),
    preset: str = Query("", description="Filter by preset name"),
    algorithm: str = Query("", description="Filter by algorithm"),
    min_score: Optional[float] = Query(None),
    max_score: Optional[float] = Query(None),
    sort_by: str = Query("timestamp_end", description="run_id|preset_name|max_score|timestamp_end"),
    sort_order: str = Query("DESC", description="ASC|DESC"),
    limit: int = Query(200),
) -> List[Dict[str, Any]]:
    db = MetadataManager()
    rows = db.find_training_runs(
        run_id_query=q,
        preset_name=preset or None,
        min_score=min_score,
        max_score_less_than=max_score,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    runs = [_enrich_run(r) for r in rows[:limit]]

    # Post-filter by algorithm (not in DB)
    if algorithm:
        runs = [r for r in runs if algorithm.lower() in r.get("algorithm", "").lower()]

    return runs


@router.get("/sync")
async def sync_runs() -> Dict[str, Any]:
    """Re-scan output/ directory and sync DB. Returns counts."""
    db = MetadataManager()
    db.rescan_presets()
    disk_count, deleted_count = db.rescan_runs()
    return {
        "status": "synced",
        "disk_runs": disk_count,
        "deleted_orphans": deleted_count,
    }


@router.get("/{run_id}")
async def get_run(run_id: str) -> Dict[str, Any]:
    db = MetadataManager()
    row = db.get_run_details(run_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    run = _enrich_run(row)

    # Full summary for detail view
    output_path = run.get("output_path")
    if output_path:
        summary_path = Path(output_path) / "summary_final.json"
        if summary_path.exists():
            try:
                run["summary"] = json.loads(summary_path.read_text())
            except Exception:
                run["summary"] = None

        # Resolved config
        cfg_path = Path(output_path) / "run_config_resolved.json"
        if cfg_path.exists():
            try:
                run["resolved_config"] = json.loads(cfg_path.read_text())
            except Exception:
                run["resolved_config"] = None

        run["sparkline"] = _get_sparkline(output_path)

        # List checkpoints
        chkpt_dir = Path(output_path) / "checkpoints"
        if chkpt_dir.exists():
            run["checkpoints"] = sorted(
                [d.name for d in chkpt_dir.iterdir() if d.is_dir()],
                key=lambda x: (chkpt_dir / x).stat().st_mtime,
                reverse=True,
            )
        else:
            run["checkpoints"] = []

        # List videos
        run["videos"] = [
            f.name for f in Path(output_path).glob("*.mp4")
        ]

    return run


@router.get("/{run_id}/sparkline")
async def get_sparkline(run_id: str, points: int = Query(60)) -> Dict[str, Any]:
    db = MetadataManager()
    row = db.get_run_details(run_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    output_path = row.get("output_path", "")
    return {
        "run_id": run_id,
        "sparkline": _get_sparkline(output_path, n_points=points),
    }


@router.delete("/{run_id}")
async def delete_run(run_id: str, delete_from_disk: bool = Query(True)) -> Dict[str, Any]:
    db = MetadataManager()
    row = db.get_run_details(run_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    if delete_from_disk and row.get("output_path"):
        path = Path(row["output_path"])
        if path.exists():
            shutil.rmtree(path, ignore_errors=True)

    db.delete_training_run(run_id)
    return {"status": "deleted", "run_id": run_id}


class FineTuneRequest(BaseModel):
    new_run_name: str
    mode: str = "finetune"  # "finetune" | "resume"
    config_overrides: Optional[Dict[str, Any]] = None


@router.post("/{run_id}/finetune")
async def setup_finetune(run_id: str, body: FineTuneRequest) -> Dict[str, Any]:
    """
    Prepare a fine-tune or resume run. Returns the merged config YAML
    that the frontend loads into the Monaco editor for review before launching.
    """
    from apps.rldeck.api.services.training_manager import training_manager

    db = MetadataManager()
    row = db.get_run_details(run_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    output_path = Path(row["output_path"])
    cfg_path = output_path / "run_config_resolved.json"
    if not cfg_path.exists():
        raise HTTPException(status_code=404, detail="run_config_resolved.json not found")

    config = json.loads(cfg_path.read_text())

    # Apply overrides
    if body.config_overrides:
        def deep_merge(base: dict, overrides: dict) -> dict:
            for k, v in overrides.items():
                if isinstance(v, dict) and isinstance(base.get(k), dict):
                    deep_merge(base[k], v)
                else:
                    base[k] = v
            return base
        deep_merge(config, body.config_overrides)

    config.setdefault("metadata", {})
    config["metadata"]["user_description"] = f"Continuation of {run_id}"
    config["metadata"]["run_name_prefix"] = body.new_run_name
    config["metadata"]["continuation_mode"] = body.mode
    config["metadata"]["parent_run_id"] = run_id

    # Find latest checkpoint
    chkpt_dir = output_path / "checkpoints"
    checkpoint_path = None
    if chkpt_dir.exists():
        dirs = [d for d in chkpt_dir.iterdir() if d.is_dir()]
        if dirs:
            checkpoint_path = str(max(dirs, key=lambda d: d.stat().st_mtime))

    return {
        "status": "ready",
        "run_id": run_id,
        "mode": body.mode,
        "config_yaml": yaml.dump(config, sort_keys=False, allow_unicode=True),
        "checkpoint_path": checkpoint_path,
        "parent_output_path": str(output_path),
    }


@router.post("/{run_id}/launch")
async def launch_from_run(
    run_id: str,
    config_yaml: str,
    checkpoint_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Launch a fine-tune/resume run from a YAML string (after Monaco review)."""
    from apps.rldeck.api.services.training_manager import training_manager
    from src.config.manager import ConfigManager

    if training_manager.is_running():
        raise HTTPException(status_code=400, detail="A trainer is already running.")

    try:
        raw_config = yaml.safe_load(config_yaml)
    except yaml.YAMLError as e:
        raise HTTPException(status_code=422, detail=f"Invalid YAML: {e}")

    # Repair agent block from stale run_config_resolved.json files written
    # before AgentConfig required algorithm/type/perception.
    agent_block = raw_config.get("agent", {}) if isinstance(raw_config, dict) else {}
    if isinstance(agent_block, dict) and "algorithm" not in agent_block:
        raise HTTPException(
            status_code=422,
            detail=(
                "The saved run config is missing agent.algorithm. "
                "The original run_config_resolved.json was written by an older version. "
                "Please launch a new run from the preset instead of resuming this one."
            ),
        )

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", delete=False, encoding="utf-8"
    ) as tmp:
        tmp.write(config_yaml)
        temp_path = tmp.name

    try:
        config_manager = ConfigManager()
        run_config = config_manager.load_config_from_path(temp_path)
        training_manager.start_run(run_config, checkpoint_path=checkpoint_path)
        return {"status": "started", "parent_run_id": run_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        try:
            os.unlink(temp_path)
        except Exception:
            pass


@router.post("/clean-orphans")
async def clean_orphans() -> Dict[str, Any]:
    """Delete output folders that have no DB entry."""
    from pathlib import Path as P
    import shutil

    db = MetadataManager()
    conn = db.get_connection()
    cursor = conn.execute("SELECT output_path FROM training_runs")
    db_paths = {P(row["output_path"]).resolve() for row in cursor.fetchall()}
    conn.close()

    output_dir = P("output")
    deleted = []
    if output_dir.exists():
        for run_dir in output_dir.glob("*/*/*"):
            if run_dir.is_dir() and run_dir.resolve() not in db_paths:
                shutil.rmtree(run_dir, ignore_errors=True)
                deleted.append(run_dir.name)

    return {"status": "cleaned", "deleted_count": len(deleted), "deleted": deleted}


class OpenFolderRequest(BaseModel):
    path: str



@router.get("/{run_id}/metrics_raw")
async def get_metrics_raw(run_id: str) -> Dict[str, Any]:
    """
    Return per-episode raw metrics for graph restore and autopilot analysis.

    Reads metrics_raw.jsonl written by TrainingMetricsManager._append_raw_metrics().
    Falls back to interval_summaries from summary_final.json for completed runs
    that pre-date the metrics_raw.jsonl feature.
    """
    db = MetadataManager()
    row = db.get_run_details(run_id)
    if not row:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    output_path = row.get("output_path", "")
    if not output_path:
        raise HTTPException(status_code=404, detail="Run has no output path")

    # Primary: metrics_raw.jsonl (full episode resolution)
    raw_path = Path(output_path) / "metrics_raw.jsonl"
    if raw_path.exists():
        try:
            episodes = []
            with open(raw_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            episodes.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
            return {
                "run_id": run_id,
                "source": "metrics_raw",
                "episode_count": len(episodes),
                "episodes": episodes,
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to read metrics_raw.jsonl: {e}")

    # Fallback: interval summaries from summary_final.json
    summary_path = Path(output_path) / "summary_final.json"
    if summary_path.exists():
        try:
            summary = json.loads(summary_path.read_text())
            episodes = summary.get("episode_data", [])
            if not episodes:
                intervals = summary.get("interval_summaries",
                    summary.get("results_summary", {}).get("interval_summaries", []))
                episodes = [
                    {
                        "ep":        iv.get("end_ep", iv.get("start_ep")),
                        "score":     iv.get("avg_score"),
                        "avg_score": iv.get("avg_score"),
                        "loss":      iv.get("avg_loss"),
                    }
                    for iv in intervals if iv
                ]
            return {
                "run_id": run_id,
                "source": "summary_fallback",
                "episode_count": len(episodes),
                "episodes": episodes,
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to read summary_final.json: {e}")

    raise HTTPException(status_code=404, detail="No metrics data found for this run")

@router.post("/open-folder")
async def open_folder(body: OpenFolderRequest) -> Dict[str, Any]:
    """Open a folder in the system file manager."""
    import subprocess, sys
    path = body.path
    if not Path(path).exists():
        raise HTTPException(status_code=404, detail=f"Path not found: {path}")
    try:
        if sys.platform == "win32":
            import os; os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
        return {"status": "opened", "path": path}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{run_id}/videos")
async def get_run_videos(run_id: str) -> Dict[str, Any]:
    """Return available video files for a run, with latest_url for direct playback."""
    import os
    from pathlib import Path

    run_dir = None

    # 1. Try DB first
    from src.utils.metadata_manager import MetadataManager
    db = MetadataManager()
    row = db.get_run_details(run_id)
    if row and row.get("output_path"):
        run_dir = Path(row["output_path"])

    # 2. If not in DB, fallback to scanning roots (vital for ongoing runs)
    if not run_dir or not run_dir.exists():
        roots =[Path("output"), Path("outputs"), Path("workspace/runs")]
        for root in roots:
            for candidate in root.rglob(run_id):
                if candidate.is_dir():
                    run_dir = candidate
                    break
            if run_dir: break

    if not run_dir or not run_dir.exists():
        raise HTTPException(status_code=404, detail=f"Run {run_id} output directory not found")

    # Search video subdirs in priority order
    search_paths = [
        run_dir / "video" / "interval_videos",
        run_dir / "video" / "overall_highlights",
        run_dir / "video",
        run_dir,
    ]

    all_videos = []
    for search_path in search_paths:
        if search_path.exists():
            vids = sorted(search_path.glob("*.mp4"), key=os.path.getmtime)
            all_videos.extend(vids)

    if not all_videos:
        return {"videos":[], "latest_url": None}

    latest = all_videos[-1]

    # OS-agnostic path extraction (fixes Windows backslash URL corruption)
    def get_rel_path(p: Path) -> str:
        try:
            parts = p.parts
            if "output" in parts:
                idx = parts.index("output")
                return "/".join(parts[idx+1:])
            elif "outputs" in parts:
                idx = parts.index("outputs")
                return "/".join(parts[idx+1:])
            return p.name
        except Exception:
            return p.name

    latest_url = f"/output/{get_rel_path(latest)}"

    return {
        "videos":[get_rel_path(v) for v in all_videos],
        "latest_url": latest_url,
        "count": len(all_videos),
    }
