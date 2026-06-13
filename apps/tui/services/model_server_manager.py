# apps/tui/services/model_server_manager.py
import asyncio
import os
import signal
import shlex
from typing import List, Optional, Any, Dict
from textual.app import App
from textual.message import Message

class ServerLog(Message):
    """Message sent to the UI containing a line of server output."""
    def __init__(self, line: str, is_stderr: bool = False):
        super().__init__()
        self.line = line
        self.is_stderr = is_stderr

class ServerStatus(Message):
    """Message sent to the UI to update the connection/process status."""
    def __init__(self, is_running: bool, error: bool = False, status_text: Optional[str] = None):
        super().__init__()
        self.is_running = is_running
        self.error = error
        self.status_text = status_text

class ModelServerManager:
    """
    Manages the lifecycle of the LLM server process.
    Handles starting, stopping, and monitoring the subprocess with Conda support.
    """
    def __init__(self, app: App):
        self.app = app
        self.server_process: Optional[asyncio.subprocess.Process] = None
        self.pid_file_path = "workspace/.server.pid"

    def is_running(self) -> bool:
        """Checks if the server process is currently active."""
        return self.server_process is not None and self.server_process.returncode is None

    def check_for_orphaned_server(self) -> Optional[int]:
        """Checks if a server PID file exists and if that process is still alive."""
        if not os.path.exists(self.pid_file_path):
            return None
        try:
            with open(self.pid_file_path, "r") as f:
                pid = int(f.read().strip())
            # signal 0 checks for existence without killing
            os.kill(pid, 0)
            return pid
        except (ValueError, OSError, ProcessLookupError):
            if os.path.exists(self.pid_file_path):
                os.remove(self.pid_file_path)
            return None

    def start_server(self, command_list: List[str], env_vars: Optional[Dict[str, str]] = None, cwd: Optional[str] = None):
        """Launches the server subprocess using an exclusive worker."""
        if self.is_running():
            return
        self.app.run_worker(
            self._run_server_subprocess(command_list, env_vars, cwd),
            exclusive=True,
            group="model_server_process"
        )

    def stop_server(self, pid_to_kill: Optional[int] = None):
        """Kills the process group but lets the background worker handle variable cleanup."""
        target_pid = pid_to_kill or (self.server_process.pid if self.server_process else None)
        if target_pid:
            try:
                # Use killpg because conda/shell creates a process group (via os.setsid)
                os.killpg(os.getpgid(target_pid), signal.SIGTERM)
                self.app.notify("Termination signal sent.")
            except Exception:
                try:
                    os.kill(target_pid, signal.SIGKILL)
                except Exception:
                    pass

        # Note: We do NOT set self.server_process = None here.
        # This prevents the 'NoneType object has no attribute wait' error.
        # The finally block in _run_server_subprocess handles the cleanup.

    async def _run_server_subprocess(self, command: List[str], env_vars: Optional[Dict[str, str]], cwd: Optional[str]):
        """Internal async method to handle execution, log streaming, and cleanup."""
        try:
            process_env = {**os.environ, "PYTHONUNBUFFERED": "1"}
            if env_vars:
                process_env.update(env_vars)

            cmd_str = shlex.join(command)

            # --- Feedback Phase ---
            if "conda" in cmd_str:
                self.app.post_message(ServerLog("[bold yellow]CONDA:[/] Activating environment..."))

            if cwd:
                self.app.post_message(ServerLog(f"[dim]DIR:[/] {cwd}"))

            self.app.post_message(ServerLog(f"[cyan]RUN:[/] {cmd_str}"))

            # --- Spawning Phase ---
            self.server_process = await asyncio.create_subprocess_shell(
                cmd_str,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=process_env,
                cwd=cwd or os.getcwd(),
                preexec_fn=os.setsid # Create process group so we can kill all children later
            )

            # Record PID for orphan detection
            with open(self.pid_file_path, "w") as f:
                f.write(str(self.server_process.pid))

            self.app.post_message(ServerStatus(is_running=True, status_text=f"PID: {self.server_process.pid}"))

            # --- Monitoring Phase ---
            # Concurrently read stdout and stderr
            await asyncio.gather(
                self._read_stream(self.server_process.stdout, is_stderr=False),
                self._read_stream(self.server_process.stderr, is_stderr=True)
            )

            # Wait for the process to actually exit after pipes close
            if self.server_process is not None:
                await self.server_process.wait()

        except Exception as e:
            # We ignore errors if the process was intentionally killed
            if self.server_process is not None:
                self.app.post_message(ServerLog(f"CRITICAL START ERROR: {e}", is_stderr=True))
                self.app.post_message(ServerStatus(is_running=False, error=True))
        finally:
            # --- Cleanup Phase (Single Source of Truth) ---
            if os.path.exists(self.pid_file_path):
                try:
                    os.remove(self.pid_file_path)
                except OSError:
                    pass
            self.server_process = None
            self.app.post_message(ServerStatus(is_running=False))

    async def _read_stream(self, stream: asyncio.StreamReader, is_stderr: bool):
        """Reads a stream line by line and posts it to the app, catching closure errors."""
        while True:
            try:
                line = await stream.readline()
                if not line:
                    break
                line_str = line.decode('utf-8', errors='replace').strip()
                if line_str:
                    self.app.post_message(ServerLog(line_str, is_stderr=is_stderr))
            except (asyncio.CancelledError, GeneratorExit):
                break
            except Exception:
                # Catch closed pipes during stop_server
                break
