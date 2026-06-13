# apps/tui/services/benchmark_service.py

import asyncio
import os
import sys
import json
import tempfile
import yaml
from typing import Dict, Any, Optional

from textual.app import App
from textual.worker import get_current_worker

from ..ui.messages import BenchmarkLog, BenchmarkUpdate, BenchmarkCompleted

class BenchmarkService:
    def __init__(self, app: App):
        self.app = app
        self.benchmark_process: Optional[asyncio.subprocess.Process] = None

    async def run_benchmark(self, benchmark_params: Dict[str, Any]):
        worker = get_current_worker()
        final_metrics: Optional[Dict[str, Any]] = None

        def log(msg: str):
            if not worker.is_cancelled:
                self.app.post_message(BenchmarkLog(msg))

        try:
            log("[cyan]Benchmark starting...[/cyan]")
            preset_name = benchmark_params["preset_name"]
            device = benchmark_params["device"]
            mixed_precision = benchmark_params["mixed_precision"]

            # FIXED: Use apps.cli.main
            command = [
                sys.executable, "-m", "apps.cli.main", "train",
                "--preset", preset_name,
                "--device", device
            ]
            if mixed_precision:
                command.append("--mixed-precision")

            log(f"Executing command: {' '.join(command)}")

            self.benchmark_process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                env={**os.environ, "PYTHONUNBUFFERED": "1"}, cwd="."
            )

            async def read_ipc(stream):
                buffer = ""
                while True:
                    chunk = await stream.read(4096)
                    if not chunk: break
                    buffer += chunk.decode('utf-8', errors='replace')
                    while "::IPC_MESSAGE_END" in buffer:
                        start_index = buffer.find("IPC_MESSAGE_START::")
                        end_index = buffer.find("::IPC_MESSAGE_END")
                        if start_index == -1:
                            buffer = buffer[end_index + len("::IPC_MESSAGE_END"):]
                            continue
                        json_str = buffer[start_index + len("IPC_MESSAGE_START::"):end_index]
                        self._process_ipc_message(json_str)
                        buffer = buffer[end_index + len("::IPC_MESSAGE_END"):]

            async def read_stderr(stream):
                nonlocal final_metrics
                while True:
                    line = await stream.readline()
                    if not line: break
                    line_str = line.decode('utf-8', errors='replace').strip()
                    if not line_str: continue
                    try:
                        data = json.loads(line_str)
                        if isinstance(data, dict):
                            if data.get("type") == "perf_metric":
                                self.app.post_message(BenchmarkUpdate(data))
                            elif data.get("type") == "final_perf_metric":
                                final_metrics = data
                    except json.JSONDecodeError:
                        self.app.post_message(BenchmarkLog(f"[dim]{line_str}[/dim]"))

            await asyncio.gather(
                read_ipc(self.benchmark_process.stdout),
                read_stderr(self.benchmark_process.stderr)
            )

            return_code = await self.benchmark_process.wait()
            if return_code == 0:
                log("[bold green]Benchmark finished successfully.[/bold green]")
                self.app.post_message(BenchmarkCompleted(success=True, final_metrics=final_metrics, config=benchmark_params))
            else:
                log(f"[bold red]Benchmark failed with exit code {return_code}.[/bold red]")
                self.app.post_message(BenchmarkCompleted(success=False))

        except Exception as e:
            log(f"[bold red]FATAL ERROR in BenchmarkService: {e}[/bold red]")
            self.app.post_message(BenchmarkCompleted(success=False))
        finally:
            self.benchmark_process = None

    def _process_ipc_message(self, json_str: str):
        try:
            data = json.loads(json_str)
            if isinstance(data, dict) and "type" in data and "payload" in data:
                msg_type = data.get("type")
                payload = data.get("payload", {})

                if msg_type == "metric_update":
                    log_line = payload.get("formatted_log_line")
                    if log_line:
                        self.app.post_message(BenchmarkLog(log_line))
                    self.app.post_message(BenchmarkUpdate(payload))

                elif msg_type == "status_update":
                    status = payload.get("status")
                    if status == "warmup":
                        warmup_payload = {
                            "warmup_progress": payload.get("progress", 0),
                            "warmup_total": payload.get("total", 1)
                        }
                        self.app.post_message(BenchmarkUpdate(warmup_payload))
                    elif status == "started":
                        self.app.post_message(BenchmarkLog("[yellow]STATUS:[/] Process initialized. Waiting for warmup..."))
                        self.app.post_message(BenchmarkUpdate({"status_text": "Initializing..."}))
                    else:
                        log_line = payload.get("message")
                        if log_line:
                            self.app.post_message(BenchmarkLog(f"[yellow]STATUS:[/] {log_line}"))
        except (json.JSONDecodeError):
            pass

    def abort_benchmark(self):
        if self.benchmark_process and self.benchmark_process.returncode is None:
            self.benchmark_process.terminate()
            self.app.post_message(BenchmarkLog("[bold yellow]Benchmark aborted by user.[/bold yellow]"))
