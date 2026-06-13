import sys
import socket
import json
import os
import time
import collections
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Deque

from PyQt6.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QWidget,
                             QHBoxLayout, QCheckBox, QFrame, QPushButton, QLabel,
                             QComboBox, QSpinBox, QGridLayout)
from PyQt6.QtCore import QThread, pyqtSignal, Qt, QTimer
import pyqtgraph as pg
import numpy as np

# --- Configuration ---
class Config:
    UDP_IP = "127.0.0.1"
    UDP_PORT = 61116
    SETTINGS_FILE = Path("data/user_config/plotter_settings.json")
    DARK_BACKGROUND = "#1e1e1e"
    DARK_AXIS_PEN = pg.mkPen(color='#666666')
    MAX_DATA_POINTS = 5000  # Increased for longer analysis

    CLR_SCORE = "#32a8a8"
    CLR_LOSS = "#d62728"
    CLR_STEPS = "#52d652"
    CLR_AVG = "#ff9900"
    CLR_BLUE = "#007acc"
    CLR_RED_DESAT = "#a84343"
    CLR_GOLD = "#FFD700"

class Metrics(Enum):
    SCORE = "Score"
    AVG_SCORE = "Avg. Score"
    AVG_LOSS = "Avg. Loss"
    EP_STEPS = "Episode Steps"
    AVG_STEPS = "Avg. Steps"
    SPS = "Steps / Sec"

    @classmethod
    def get_plottable(cls) -> List['Metrics']:
        return [cls.SCORE, cls.AVG_SCORE, cls.AVG_LOSS, cls.EP_STEPS, cls.AVG_STEPS, cls.SPS]

COLOR_MAP = {
    Metrics.SCORE: Config.CLR_SCORE,
    Metrics.AVG_SCORE: Config.CLR_AVG,
    Metrics.AVG_LOSS: Config.CLR_LOSS,
    Metrics.EP_STEPS: Config.CLR_STEPS,
    Metrics.AVG_STEPS: "#ad52d6", # Purple
    Metrics.SPS: "#cccccc"
}

# --- Listener ---
class MetricsListenerThread(QThread):
    newData = pyqtSignal(dict)
    def __init__(self):
        super().__init__()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.bind((Config.UDP_IP, Config.UDP_PORT))
            self.sock.settimeout(0.5)
            self.running = True
        except: self.running = False

    def run(self):
        while self.running:
            try:
                data, _ = self.sock.recvfrom(8192)
                self.newData.emit(json.loads(data.decode('utf-8')))
            except: continue
    def stop(self):
        self.running = False
        self.wait(1000)

# --- Main App ---
class LivePlotterWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Grid World V1 - Advanced Live Monitor")
        self.setGeometry(100, 100, 1280, 850)

        # State
        self.settings = self._load_settings()
        self.all_time_high = self.settings.get("all_time_high", 0.0)
        self.run_high = 0.0
        self.start_time = None
        self.last_ep = 0

        # Buffers for calculation
        self.raw_history = {m: [] for m in Metrics}
        self.episode_history = []
        self.death_history: Deque[str] = collections.deque(maxlen=100)

        self.checkboxes: Dict[Metrics, QCheckBox] = {}
        self.plots: List[pg.PlotItem] = []
        self.curves: Dict[Metrics, pg.PlotDataItem] = {}

        self._setup_ui()
        self._setup_listener()

        self.timer = QTimer()
        self.timer.timeout.connect(self._update_clock)
        self.timer.start(1000)

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        self.main_layout = QVBoxLayout(central)
        self.main_layout.setSpacing(5)

        # --- ROW 1: System Status ---
        row1 = QHBoxLayout()
        self.status_lbl = QLabel("STATUS: IDLE"); self.status_lbl.setStyleSheet("color: yellow; font-weight: bold;")
        self.time_lbl = QLabel("TIME: 00:00:00"); self.time_lbl.setStyleSheet("color: #aaa;")
        self.sps_lbl = QLabel("SPS: 0.0"); self.sps_lbl.setStyleSheet(f"color: {Config.CLR_SCORE};")

        # High Score Section (Separate)
        hs_frame = QFrame()
        hs_frame.setStyleSheet("background: #252525; border-radius: 5px; padding: 2px 10px;")
        hs_layout = QHBoxLayout(hs_frame)
        self.run_high_lbl = QLabel("Best (Run): 0"); self.run_high_lbl.setStyleSheet("color: white; border: none;")
        self.all_high_lbl = QLabel(f"Best (All Time): {self.all_time_high}"); self.all_high_lbl.setStyleSheet(f"color: {Config.CLR_GOLD}; border: none;")
        hs_layout.addWidget(self.run_high_lbl); hs_layout.addSpacing(20); hs_layout.addWidget(self.all_high_lbl)

        row1.addWidget(self.status_lbl); row1.addStretch(); row1.addWidget(hs_frame); row1.addStretch(); row1.addWidget(self.sps_lbl); row1.addWidget(self.time_lbl)
        self.main_layout.addLayout(row1)

        # --- ROW 2: KPIs ---
        row2 = QHBoxLayout()
        self.avg_score_lbl = QLabel("Avg Score (100): N/A"); self.avg_score_lbl.setStyleSheet(f"color: {Config.CLR_AVG}; font-weight: bold;")
        self.delta_lbl = QLabel("Score Δ (100): N/A"); self.delta_lbl.setStyleSheet("color: #52d6d6; font-weight: bold;")
        self.death_ratio_lbl = QLabel("Death Ratio (100): W:0% | S:0% | T:0%"); self.death_ratio_lbl.setStyleSheet("color: #a84343; font-weight: bold;")

        row2.addWidget(self.avg_score_lbl); row2.addStretch(); row2.addWidget(self.delta_lbl); row2.addStretch(); row2.addWidget(self.death_ratio_lbl)
        self.main_layout.addLayout(row2)

        # --- Graphics Area ---
        self.graph_container = pg.GraphicsLayoutWidget()
        self.graph_container.setBackground(Config.DARK_BACKGROUND)
        self.main_layout.addWidget(self.graph_container, 1)

        # --- Controls Area ---
        controls_frame = QFrame()
        ctrl_layout = QHBoxLayout(controls_frame)

        # Metric Toggles
        for m in Metrics.get_plottable():
            cb = QCheckBox(m.value); cb.setStyleSheet(f"color: {COLOR_MAP[m]}; font-weight: bold;")
            cb.setChecked(self.settings.get(f"show_{m.name}", True))
            cb.stateChanged.connect(self._rebuild_grid)
            self.checkboxes[m] = cb; ctrl_layout.addWidget(cb)

        ctrl_layout.addStretch()

        # Calculation Windows
        ctrl_layout.addWidget(QLabel("Avg Window:"))
        self.avg_window_spin = QSpinBox(); self.avg_window_spin.setRange(1, 1000); self.avg_window_spin.setValue(self.settings.get("avg_window", 100))
        ctrl_layout.addWidget(self.avg_window_spin)

        ctrl_layout.addWidget(QLabel("Delta Window:"))
        self.delta_window_spin = QSpinBox(); self.delta_window_spin.setRange(1, 1000); self.delta_window_spin.setValue(self.settings.get("delta_window", 100))
        ctrl_layout.addWidget(self.delta_window_spin)

        # Buttons
        self.multi_view_btn = QCheckBox("Multi-View"); self.multi_view_btn.setChecked(self.settings.get("multi_view", True))
        self.multi_view_btn.stateChanged.connect(self._rebuild_grid); ctrl_layout.addWidget(self.multi_view_btn)

        reset_btn = QPushButton("Reset Run"); reset_btn.setStyleSheet(f"background: {Config.CLR_BLUE}; color: white;"); reset_btn.clicked.connect(self.reset_data)
        quit_btn = QPushButton("Quit"); quit_btn.setStyleSheet(f"background: {Config.CLR_RED_DESAT}; color: white;"); quit_btn.clicked.connect(self.close)
        ctrl_layout.addWidget(reset_btn); ctrl_layout.addWidget(quit_btn)

        self.main_layout.addWidget(controls_frame)
        self._rebuild_grid()

    def _rebuild_grid(self):
        """Dynamically builds the grid of plots based on selection."""
        self.graph_container.clear()
        self.plots = []
        self.curves = {}

        active_metrics = [m for m, cb in self.checkboxes.items() if cb.isChecked()]

        if not self.multi_view_btn.isChecked() or len(active_metrics) <= 1:
            # Single View
            p = self.graph_container.addPlot()
            self.plots.append(p)
            for m in active_metrics:
                self.curves[m] = p.plot(pen=pg.mkPen(COLOR_MAP[m], width=2), name=m.value)
        else:
            # Grid View
            cols = 2 if len(active_metrics) > 1 else 1
            for i, m in enumerate(active_metrics):
                row, col = divmod(i, cols)
                p = self.graph_container.addPlot(row=row, col=col, title=m.value)
                p.getAxis('left').setPen(Config.DARK_AXIS_PEN)
                p.getAxis('bottom').setPen(Config.DARK_AXIS_PEN)
                self.curves[m] = p.plot(pen=pg.mkPen(COLOR_MAP[m], width=2))
                self.plots.append(p)

        self._refresh_plots()

    def handle_new_data(self, msg: dict):
        if self.start_time is None: self.start_time = time.time()
        ep = msg.get("episode_current")
        if ep is None: return
        if ep < self.last_ep: self.reset_data()
        self.last_ep = ep

        # High Scores
        score = msg.get("score", 0)
        if score > self.run_high:
            self.run_high = score
            self.run_high_lbl.setText(f"Best (Run): {int(self.run_high)}")
        if score > self.all_time_high:
            self.all_time_high = score
            self.all_high_lbl.setText(f"Best (All Time): {int(self.all_time_high)}")

        # Death Ratio
        reason = msg.get("termination_reason", "running")
        if reason != "running": self.death_history.append(reason)

        # Store Data
        self.episode_history.append(ep)
        self.raw_history[Metrics.SCORE].append(score)
        self.raw_history[Metrics.EP_STEPS].append(msg.get("steps_current", 0))
        self.raw_history[Metrics.AVG_LOSS].append(msg.get("avg_loss_100", 0))
        self.raw_history[Metrics.SPS].append(msg.get("steps_per_sec", 0))

        # Calculate Custom Moving Averages
        win = self.avg_window_spin.value()
        avg_score = np.mean(self.raw_history[Metrics.SCORE][-win:])
        avg_steps = np.mean(self.raw_history[Metrics.EP_STEPS][-win:])
        self.raw_history[Metrics.AVG_SCORE].append(avg_score)
        self.raw_history[Metrics.AVG_STEPS].append(avg_steps)

        # Calculate Delta
        d_win = self.delta_window_spin.value()
        delta = 0.0
        if len(self.raw_history[Metrics.SCORE]) > d_win:
            prev_avg = np.mean(self.raw_history[Metrics.SCORE][-d_win*2 : -d_win])
            delta = avg_score - prev_avg

        # Update UI Labels
        self.avg_score_lbl.setText(f"Avg Score ({win}): {avg_score:.2f}")
        self.delta_lbl.setText(f"Score Δ ({d_win}): {delta:+.2f}")
        self.sps_lbl.setText(f"SPS: {msg.get('steps_per_sec', 0.0):.1f}")
        self.status_lbl.setText(f"STATUS: RUNNING (EP {ep})")

        self._update_death_ratio_label()
        self._refresh_plots()

    def _update_death_ratio_label(self):
        if not self.death_history: return
        total = len(self.death_history)
        w = self.death_history.count("wall_collision") / total * 100
        s = self.death_history.count("self_collision") / total * 100
        t = self.death_history.count("timeout") / total * 100
        self.death_ratio_lbl.setText(f"Death Ratio ({total}): W:{w:.0f}% | S:{s:.0f}% | T:{t:.0f}%")

    def _refresh_plots(self):
        for m, curve in self.curves.items():
            if m in self.raw_history and len(self.raw_history[m]) > 0:
                curve.setData(self.episode_history, self.raw_history[m])

    def _update_clock(self):
        if self.start_time:
            elapsed = int(time.time() - self.start_time)
            self.time_lbl.setText(f"TIME: {time.strftime('%H:%M:%S', time.gmtime(elapsed))}")

    def reset_data(self):
        for m in Metrics: self.raw_history[m] = []
        self.episode_history = []
        self.death_history.clear()
        self.run_high = 0.0
        self.start_time = time.time()
        self._rebuild_grid()

    def _load_settings(self) -> dict:
        try:
            with open(Config.SETTINGS_FILE, 'r') as f: return json.load(f)
        except: return {}

    def closeEvent(self, event):
        settings = {
            "all_time_high": self.all_time_high,
            "multi_view": self.multi_view_btn.isChecked(),
            "avg_window": self.avg_window_spin.value(),
            "delta_window": self.delta_window_spin.value()
        }
        for m, cb in self.checkboxes.items(): settings[f"show_{m.name}"] = cb.isChecked()
        os.makedirs(Config.SETTINGS_FILE.parent, exist_ok=True)
        with open(Config.SETTINGS_FILE, 'w') as f: json.dump(settings, f, indent=4)
        self.listener_thread.stop()
        event.accept()

    def _setup_listener(self):
        self.listener_thread = MetricsListenerThread()
        if self.listener_thread.running:
            self.listener_thread.newData.connect(self.handle_new_data)
            self.listener_thread.start()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    win = LivePlotterWindow()
    win.show()
    sys.exit(app.exec())
