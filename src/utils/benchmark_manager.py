# src/utils/benchmark_manager.py
import os
import json
import uuid
import pathlib
from typing import List, Dict, Any, Optional

_PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[2]
BENCHMARKS_DIR = _PROJECT_ROOT / "data" / "benchmarks"

class BenchmarkManager:
    def __init__(self, benchmark_dir: str = None):
        # Allow override, but default to new data structure
        self.benchmark_dir = pathlib.Path(benchmark_dir) if benchmark_dir else BENCHMARKS_DIR
        self.benchmark_dir.mkdir(parents=True, exist_ok=True)

    def save_result(self, result_data: Dict[str, Any]) -> str:
        result_id = f"benchmark_{uuid.uuid4().hex[:8]}"
        result_data["result_id"] = result_id
        filepath = self.benchmark_dir / f"{result_id}.json"
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(result_data, f, indent=2)
            return result_id
        except (IOError, TypeError) as e:
            raise IOError(f"Failed to save benchmark result: {e}") from e

    def list_results(self) -> List[Dict[str, Any]]:
        results = []
        for json_file in sorted(self.benchmark_dir.glob("*.json"), key=os.path.getmtime, reverse=True):
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    results.append(data)
            except (IOError, json.JSONDecodeError):
                continue
        return results

    def load_result(self, result_id: str) -> Optional[Dict[str, Any]]:
        filepath = self.benchmark_dir / f"{result_id}.json"
        if not filepath.exists():
            return None
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (IOError, json.JSONDecodeError):
            return None

    def delete_result(self, result_id: str) -> bool:
        filepath = self.benchmark_dir / f"{result_id}.json"
        if filepath.exists():
            try:
                os.remove(filepath)
                return True
            except OSError:
                return False
        return False
