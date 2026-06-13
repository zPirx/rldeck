import os
import subprocess
import time
import socket
import logging
import sys

logger = logging.getLogger(__name__)

class TensorBoardManager:
    def __init__(self, logdir: str = "output", port: int = 6006):
        self.logdir = os.path.abspath(logdir)
        self.port = port
        self.process = None
        self.error_log = os.path.abspath("data/temp/tensorboard_errors.log")
        os.makedirs(os.path.dirname(self.error_log), exist_ok=True)

    def start(self):
        if self.is_running():
            logger.info(f"TensorBoard already detected on port {self.port}")
            return f"http://localhost:{self.port}"

        os.makedirs(self.logdir, exist_ok=True)

        cmd = [
            sys.executable, "-m", "tensorboard.main",
            "--logdir", self.logdir,
            "--port", str(self.port),
            "--host", "0.0.0.0"
        ]

        logger.info(f"Starting TensorBoard: {' '.join(cmd)}")

        with open(self.error_log, "w") as f_err:
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=f_err,
                env=os.environ.copy()
            )

        time.sleep(3)
        if self.process.poll() is not None:
            return None

        return f"http://localhost:{self.port}"

    def stop(self):
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
            self.process = None

    def is_running(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            return s.connect_ex(('127.0.0.1', self.port)) == 0

tb_manager = TensorBoardManager()
