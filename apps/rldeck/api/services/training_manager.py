# apps/rldeck/api/services/training_manager.py

import multiprocessing
import logging
import time
import threading
from typing import Optional, Dict, Any, List
import psutil
from src.config.schema import RunConfig

logger = logging.getLogger(__name__)
ctx = multiprocessing.get_context("spawn")
DEFAULT_IPC_PORT = 61115


def _run_trainer_process(
    run_config_dict: Dict[str, Any],
    log_queue: "ctx.Queue",
    metrics_queue: "ctx.Queue",
    frame_queue: "Optional[ctx.Queue]" = None,
):
    import logging
    import os
    import traceback
    from src.training.session_builder import TrainingSessionBuilder
    from src.models.model_factory import ModelFactory
    from src.core.component_registry import (
        ENV_REGISTRY, FEATURE_EXTRACTOR_REGISTRY, ALGORITHM_REGISTRY,
    )

    try:
        import signal
        # Catch the shutdown signal from Uvicorn or OS and turn it into a clean interrupt
        def handle_sigterm(signum, frame):
            raise KeyboardInterrupt("SIGTERM received: Saving data before shutdown...")
        signal.signal(signal.SIGTERM, handle_sigterm)

        os.setpgrp()

        class QueueHandler(logging.Handler):
            def emit(self, record):
                try:
                    msg = self.format(record)

                    # ── Noise filter: drop IPC wire frames and TF internals ──
                    # ── Hard noise filter (never show these) ────────
                    _hard_noise = (
                        "IPC_MESSAGE" in msg
                        or "BaseCollectiveExecutor" in msg
                        or "XLA" in msg
                        or msg.strip() == ""
                    )
                    if _hard_noise:
                        return
                    # ── Soft noise: system-only, kind=system, filtered
                    # when Raw is OFF. These are correct system messages
                    # but not useful training signal in the log terminal.
                    _system_only = (
                        "Video saved to" in msg
                        or "video saved to" in msg
                        or msg.startswith("Checkpoint saved")
                        or "summary saved:" in msg
                        or "logged to metadata" in msg
                        or "heartbeat" in msg.lower()
                    )
                    # (these fall through to kind="system" below — no return)

                    level = record.levelname.lower()

                    # ── Strip redundant level prefix that the formatter prepends ──
                    for _prefix in ("INFO:", "ERROR:", "WARNING:", "DEBUG:", "CRITICAL:"):
                        if msg.startswith(_prefix):
                            msg = msg[len(_prefix):].strip()
                            break

                    # ── Classify at call site — no regex on the frontend ──
                    if level in ("error", "critical"):
                        kind = "error"
                    elif level == "warning":
                        kind = "warn"
                    else:
                        kind = "system"   # default; metrics_manager overrides for episode/summary

                    log_queue.put_nowait({
                        "type":    "log",
                        "kind":    kind,
                        "message": msg.strip(),
                    })
                except Exception:
                    pass

        qh = QueueHandler()
        # FIX: Removed %(name)s: so the frontend regex can parse "Ep 10/2000..." cleanly
        qh.setFormatter(logging.Formatter("%(message)s"))
        qh.setLevel(logging.DEBUG)

        root = logging.getLogger()
        root.handlers.clear()
        root.setLevel(logging.DEBUG)
        root.addHandler(qh)

        root.info("[system] Trainer process started — initializing…")

        from src.config.schema import RunConfig
        checkpoint_path = run_config_dict.pop("_resume_checkpoint_path", None)
        run_config = RunConfig(**run_config_dict)
        builder = TrainingSessionBuilder(
            run_config=run_config,
            model_factory=ModelFactory(),
            env_registry=ENV_REGISTRY,
            feature_extractor_registry=FEATURE_EXTRACTOR_REGISTRY,
            algorithm_registry=ALGORITHM_REGISTRY,
            metrics_queue=metrics_queue,
            frame_queue=frame_queue,
        )

        _run_folder = os.path.basename(builder.resolved_output_dir)
        root.info(f"[system] Output folder: {_run_folder}")

        preset_name = (
            run_config_dict.get("_base_preset_name_for_logging")
            or run_config_dict.get("metadata", {}).get("run_name_prefix", "unknown")
        )
        metrics_queue.put({
            "type": "run_name",
            "run_name": _run_folder,
            "preset_name": preset_name,
        })

        trainer = builder.build()
        root.info("[system] Initialization complete — training starting…")
        resume_data = None
        if checkpoint_path:
            try:
                from src.training.checkpoint_manager import CheckpointManager
                resume_data = CheckpointManager.load_checkpoint_data(checkpoint_path)
                root.info(f"[system] Resuming from checkpoint: {checkpoint_path}")
            except Exception as _ckpt_err:
                root.warning(f"[system] Could not load checkpoint ({_ckpt_err}) — starting fresh.")
        trainer.train(resume_checkpoint_data=resume_data)

    except Exception as e:
        log_queue.put_nowait({"type": "log", "kind": "error", "message": f"CRITICAL ERROR: {str(e)}"})
        for line in traceback.format_exc().splitlines():
            if line.strip():
                log_queue.put_nowait({"type": "log", "kind": "error", "message": line.strip()})
    finally:
        metrics_queue.put({"type": "run_finished"})


class TrainingManager:

    def __init__(self):
        self._active_process: Optional[multiprocessing.Process] = None
        self._active_run_name: Optional[str] = None
        self._active_preset_name: Optional[str] = None
        self._run_name_resolved: bool = False
        # Queues are created lazily in start_run() so they are always
        # created in the same (spawn) context as the subprocess.
        # Creating them at __init__ time causes SemLock fork/spawn errors
        # when uvicorn --reload forks the process before spawning the trainer.
        self._log_queue: "ctx.Queue" = ctx.Queue()
        self._metrics_queue: "ctx.Queue" = ctx.Queue()
        self._last_log_time: float = time.monotonic()
        self._heartbeat_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
        self._heartbeat_thread.start()

    def _heartbeat_loop(self):
        while True:
            time.sleep(4)
            if self.is_running():
                if time.monotonic() - self._last_log_time > 8:
                    try:
                        self._log_queue.put_nowait({
                        "type": "log", "kind": "system",
                        "message": "heartbeat — training in progress",
                    })
                        self._last_log_time = time.monotonic()
                    except Exception:
                        pass

    def start_run(
        self,
        config: RunConfig,
        preset_name: Optional[str] = None,
        checkpoint_path: Optional[str] = None,
    ) -> None:
        if self.is_running():
            raise RuntimeError("A training run is already active.")

        # Recreate queues fresh for each run — avoids SemLock fork/spawn context error.
        # Old queues are discarded; any stale messages are dropped intentionally.
        self._log_queue = ctx.Queue()
        self._metrics_queue = ctx.Queue()
        self._last_log_time = time.monotonic()

        config_dict = config.model_dump(mode="json")
        if preset_name:
            config_dict["_base_preset_name_for_logging"] = preset_name
        if checkpoint_path:
            config_dict["_resume_checkpoint_path"] = checkpoint_path

        from apps.rldeck.api.websockets.metrics_ws import get_frame_queue
        self._active_process = ctx.Process(
            target=_run_trainer_process,
            args=(config_dict, self._log_queue, self._metrics_queue, get_frame_queue()),
            daemon=False,
        )
        self._active_process.start()
        # Force immediate 'Running' status so the UI connects and shows the Warmup Buffer
        self._run_name_resolved = True
        self._metrics_queue.put({"type": "status", "status": "running", "active_run": "Initialising..."})
        self._active_run_name = None
        self._active_preset_name = preset_name or config.metadata.run_name_prefix or "unknown"
        self._run_name_resolved = False

        logger.info("Trainer subprocess started (pid=%s, preset=%s)",
                    self._active_process.pid, self._active_preset_name)

    def stop_run(self) -> None:
        if not self._active_process:
            return
        try:
            p = psutil.Process(self._active_process.pid)
            children = p.children(recursive=True)
            for child in children:
                try: child.terminate()
                except psutil.NoSuchProcess: pass
            p.terminate()
            _, alive = psutil.wait_procs(children + [p], timeout=2)
            for survivor in alive:
                try: survivor.kill()
                except psutil.NoSuchProcess: pass
        except Exception:
            pass
        self._active_process = None
        self._active_run_name = None
        self._active_preset_name = None
        self._run_name_resolved = False

    def send_ipc_command(self, cmd_data: Dict[str, Any]) -> None:
        import socket, json as _json
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1.0)
                s.connect(("localhost", DEFAULT_IPC_PORT))
                s.sendall(_json.dumps(cmd_data).encode("utf-8"))
        except ConnectionRefusedError:
            logger.debug("IPC command failed on port %d: Connection refused (trainer may be starting/stopping)", DEFAULT_IPC_PORT)
        except Exception as e:
            logger.warning("IPC command failed on port %d: %s", DEFAULT_IPC_PORT, e)

    def is_running(self) -> bool:
        return self._active_process is not None and self._active_process.is_alive()

    def get_new_logs(self) -> list:  # list[str | dict] — structured or legacy
        lines = self._drain_list(self._log_queue, max_items=200)
        if lines:
            self._last_log_time = time.monotonic()
        return lines

    def get_new_metrics(self) -> List[Dict[str, Any]]:
        return self._drain_list(self._metrics_queue, max_items=200)

    def get_status(self) -> Dict[str, Any]:
        is_running = self.is_running()
        return {
            "status":      "running" if is_running else "idle",
            "pid":         self._active_process.pid if is_running else None,
            "active_run":  self._active_run_name if self._run_name_resolved else None,
            "preset_name": self._active_preset_name if is_running else None,
        }

    def shutdown(self) -> None:
        self.stop_run()
        self._log_queue.close()
        self._log_queue.join_thread()
        self._metrics_queue.close()
        self._metrics_queue.join_thread()

    @staticmethod
    def _drain_queue(q) -> None:
        while not q.empty():
            try: q.get_nowait()
            except Exception: break


    # >>> conflict_snapshot_v1
    def evaluate_conflicts_for_config(self, run_config) -> list:
        """Snapshot the conflict rules that fire for this config."""
        try:
            from src.utils.conflict_evaluator import evaluate_conflicts
            cfg_dict = run_config.model_dump(mode="json") if hasattr(run_config, "model_dump") else dict(run_config)
            return evaluate_conflicts(cfg_dict)
        except Exception as e:
            logger.warning("Conflict evaluation failed: %s", e)
            return []
    # <<< conflict_snapshot_v1

    @staticmethod
    def _drain_list(q, max_items: int) -> list:
        items =[]
        try:
            for _ in range(max_items):
                if q.empty(): break
                items.append(q.get_nowait())
        except Exception:
            pass
        return items


training_manager = TrainingManager()
