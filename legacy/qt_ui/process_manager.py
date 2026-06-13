# qt_ui/process_manager.py

import json
import sys
import re
from PyQt6.QtCore import QObject, pyqtSignal, QProcess

class ProcessManager(QObject):
    """
    Manages the execution of the backend training process.
    """
    new_metric_data = pyqtSignal(dict)
    new_log_line = pyqtSignal(str)
    process_finished = pyqtSignal(int)

    def __init__(self, base_path: str, parent=None):
        super().__init__(parent)
        self.base_path = base_path
        self.process = QProcess()
        self.process.readyReadStandardOutput.connect(self.handle_stdout)
        self.process.finished.connect(self.handle_finished)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        
        # Regex to parse metrics from the rich log line
        self.log_parser = re.compile(
            r"Ep\s+(?P<episode>\d+)/(?P<total_episodes>\d+).*?" 
            r"Score:\[/\]\s+(?P<score>[\d\.-]+).*?"
            r"Avg\(\d+\):\[/\]\s+(?P<avg_reward>[\d\.-]+).*?"
            r"Loss:\[/\]\s+(?P<loss>[\d\.-]+).*?"
            r"Eps:\s+(?P<epsilon>[\w\.-]+).*?"
            r"Steps:\s+(?P<steps>\d+)"
        )

    def start_training(self, config_path: str):
        """
        Starts the backend training script with the given config file.
        """
        if self.process.state() == QProcess.ProcessState.Running:
            print("Warning: A process is already running.")
            return

        executable = sys.executable
        module_path = "src.main_cli"
        
        command = [
            executable,
            "-m",
            module_path,
            "train",
            "--config",
            config_path
        ]
        
        self.process.setWorkingDirectory(self.base_path)
        print(f"Starting process in {self.base_path} with command: {' '.join(command)}")
        self.process.start(command[0], command[1:])

    def handle_stdout(self):
        """
        Reads and processes output from the backend process.
        Parses log lines for metric data.
        """
        while self.process.canReadLine():
            line_bytes = self.process.readLine()
            try:
                line = str(line_bytes, 'utf-8').strip()
            except UnicodeDecodeError:
                line = str(line_bytes, 'latin-1').strip()

            if not line:
                continue

            # Always emit the raw line for the log view
            self.new_log_line.emit(line)

            # Try to parse the line for metric data
            match = self.log_parser.search(line)
            if match:
                data = self._parse_matched_data(match.groupdict())
                self.new_metric_data.emit(data)

    def _parse_matched_data(self, matched_dict: dict) -> dict:
        """Converts matched string data to appropriate numeric types."""
        parsed_data = {}
        for key, value in matched_dict.items():
            try:
                if '.' in value:
                    parsed_data[key] = float(value)
                else:
                    parsed_data[key] = int(value)
            except (ValueError, TypeError):
                parsed_data[key] = value # Keep as string if conversion fails
        return parsed_data

    def handle_finished(self, exit_code: int):
        """
        Handles the process finishing.
        """
        print(f"Process finished with exit code {exit_code}")
        self.process_finished.emit(exit_code)

    def stop_process(self):
        """
        Stops the currently running process.
        """
        if self.process.state() == QProcess.ProcessState.Running:
            self.process.terminate()
            if not self.process.waitForFinished(3000):
                self.process.kill()
                print("Process killed after failing to terminate.")
