# tools/live_plotter_qt.py
import sys
import socket
import json
import os
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

from PyQt6.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QWidget,
                             QHBoxLayout, QCheckBox, QFrame, QPushButton, QLabel,
                             QComboBox)
from PyQt6.QtCore import QThread, pyqtSignal, Qt
import pyqtgraph as pg

# --- Centralized Configuration ---
class Config:
    UDP_IP = "127.0.0.1"
    UDP_PORT = 61116
    SETTINGS_FILE = Path("data/user_config/plotter_settings.json")
    DARK_BACKGROUND = "#1e1e1e"
    DARK_AXIS_PEN = pg.mkPen(color='#999999')
    MAX_DATA_POINTS = 2000

class Metrics(Enum):
    SCORE = "Score"
    SCORE_A0 = "Score A0"
    SCORE_A1 = "Score A1"
    AVG_SCORE = "Avg Sc."
    AVG_LOSS = "Avg Loss"
    STEPS = "Steps"
    EPISODE = "episode"

    @classmethod
    def get_plottable(cls) -> List['Metrics']:
        # Return all possible plottable metrics
        return [cls.SCORE, cls.SCORE_A0, cls.SCORE_A1, cls.AVG_SCORE, cls.AVG_LOSS, cls.STEPS]

COLORS = {
    Metrics.SCORE: "#32a8a8",
    Metrics.SCORE_A0: "#32a8a8",    # Cyan for Agent 0
    Metrics.SCORE_A1: "#52d652",    # Bright Green for Agent 1
    Metrics.AVG_SCORE: "#ff9900",
    Metrics.AVG_LOSS: "#d62728",    # Red
    Metrics.STEPS: "#cccccc",       # Light Grey
}

# --- Helper Functions ---
def save_settings(settings: dict) -> None:
    os.makedirs(Config.SETTINGS_FILE.parent, exist_ok=True)
    with open(Config.SETTINGS_FILE, 'w') as f:
        json.dump(settings, f, indent=2)

def load_settings() -> dict:
    if not Config.SETTINGS_FILE.exists():
        return {}
    try:
        with open(Config.SETTINGS_FILE, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}

# --- Listener Thread ---
class MetricsListenerThread(QThread):
    newData = pyqtSignal(dict)

    def __init__(self):
        super().__init__()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.bind((Config.UDP_IP, Config.UDP_PORT))
            self.sock.settimeout(1.0) # Set timeout for clean shutdown
            self.running = True
        except OSError as e:
            print(f"FATAL: Could not bind to UDP port {Config.UDP_PORT}. Is another plotter running? Error: {e}")
            self.running = False

    def run(self):
        if not self.running: return
        print(f"Listening for training metrics on UDP port {Config.UDP_PORT}...")
        while self.running:
            try:
                data, _ = self.sock.recvfrom(2048) # Increased buffer size
                if not self.running: break
                metrics = json.loads(data.decode('utf-8'))
                self.newData.emit(metrics)
            except socket.timeout:
                continue # Allows checking self.running periodically
            except (json.JSONDecodeError):
                if self.running: print("JSON decode error. Skipping packet...")
            except Exception as e:
                if self.running: print(f"Listener Error: {e}")

    def stop(self):
        self.running = False
        self.sock.close()
        self.wait(2000) # Wait for the thread to finish

# --- Main Window ---
class LivePlotterWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Live Training Metrics")
        self.setGeometry(100, 100, 1000, 600)

        self.settings = load_settings()
        self.checkboxes: Dict[Metrics, QCheckBox] = {}
        self.curves: Dict[Metrics, pg.PlotDataItem] = {}
        self.data: Dict[Metrics, list] = {metric: [] for metric in Metrics}

        self.last_episode_num = 0
        self.is_marl = False

        self._setup_ui()
        self._setup_plot()
        self._update_ui_for_mode()
        self._setup_listener()

    def _setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        status_bar = QFrame(); status_bar.setMaximumHeight(40)
        status_layout = QHBoxLayout(status_bar)
        self.avg_score_label = QLabel("Avg Score (100): N/A"); self.avg_score_label.setStyleSheet("color: #ff9900; font-weight: bold; font-size: 14px;")
        self.eta_label = QLabel("ETA: N/A"); self.eta_label.setStyleSheet("color: #cccccc; font-weight: bold; font-size: 14px;")
        status_layout.addStretch(); status_layout.addWidget(self.avg_score_label); status_layout.addStretch(); status_layout.addWidget(self.eta_label); status_layout.addStretch()
        main_layout.addWidget(status_bar)

        self.plot_widget = pg.PlotWidget()
        main_layout.addWidget(self.plot_widget, 1)

        controls_frame = QFrame(); controls_frame.setMaximumHeight(60)
        main_layout.addWidget(controls_frame)
        self._setup_controls(controls_frame)

    def _setup_controls(self, parent: QFrame):
        self.controls_layout = QHBoxLayout(parent)
        for metric in Metrics.get_plottable():
            checkbox = QCheckBox(metric.value); checkbox.setStyleSheet(f"color: {COLORS[metric]}; font-weight: bold;")
            is_checked = self.settings.get(metric.name, metric in [Metrics.AVG_SCORE, Metrics.SCORE_A0, Metrics.SCORE_A1])
            checkbox.setChecked(is_checked); checkbox.stateChanged.connect(self._update_all_curves)
            self.checkboxes[metric] = checkbox
            self.controls_layout.addWidget(checkbox)

        self.controls_layout.addStretch()
        self.controls_layout.addWidget(QLabel("Plot Style:", styleSheet="color: #cccccc; margin-right: 5px;"))
        self.style_combo = QComboBox(); self.style_combo.addItems(["Smooth Lines", "Lines + Points", "Points Only"])
        self.style_combo.setCurrentText(self.settings.get("plot_style", "Smooth Lines")); self.style_combo.currentTextChanged.connect(self._update_all_curves)
        self.controls_layout.addWidget(self.style_combo)
        self.auto_scroll_checkbox = QCheckBox("Auto-Scroll"); self.auto_scroll_checkbox.setStyleSheet("color: #cccccc; font-weight: bold; margin-left: 10px;")
        self.auto_scroll_checkbox.setChecked(self.settings.get("auto_scroll", True)); self.auto_scroll_checkbox.stateChanged.connect(self._on_auto_scroll_toggled)
        self.controls_layout.addWidget(self.auto_scroll_checkbox)
        self.toggle_legend_checkbox = QCheckBox("Show Legend"); self.toggle_legend_checkbox.setStyleSheet("color: #cccccc; font-weight: bold;")
        self.toggle_legend_checkbox.setChecked(self.settings.get("show_legend", True)); self.toggle_legend_checkbox.stateChanged.connect(self._on_legend_visibility_toggled)
        self.controls_layout.addWidget(self.toggle_legend_checkbox)
        reset_button = QPushButton("Reset"); reset_button.setStyleSheet("background-color: #ff9900; color: white; font-weight: bold; border-radius: 5px; padding: 5px; margin-left: 15px;")
        reset_button.clicked.connect(self.reset_plot_data); self.controls_layout.addWidget(reset_button)
        quit_button = QPushButton("Quit"); quit_button.setStyleSheet("background-color: #d62728; color: white; font-weight: bold; border-radius: 5px; padding: 5px; margin-left: 5px;")
        quit_button.clicked.connect(self.close); self.controls_layout.addWidget(quit_button)

    def _setup_plot(self):
        self.plot_widget.setBackground(Config.DARK_BACKGROUND); self.plot_widget.getAxis('left').setPen(Config.DARK_AXIS_PEN)
        self.plot_widget.getAxis('bottom').setPen(Config.DARK_AXIS_PEN); styles = {'color': '#999999', 'font-size': '14px'}
        self.plot_widget.setLabel('left', 'Value', **styles); self.plot_widget.setLabel('bottom', 'Episode', **styles)
        self.plot_widget.showGrid(x=True, y=True, alpha=0.3); self.legend = self.plot_widget.addLegend(); self.legend.setLabelTextColor("#cccccc")
        for metric in Metrics.get_plottable():
            self.curves[metric] = self.plot_widget.plot(name=metric.value)
        self._on_legend_visibility_toggled()

    def _setup_listener(self):
        self.listener_thread = MetricsListenerThread()
        if self.listener_thread.running:
            self.listener_thread.newData.connect(self.handle_new_data); self.listener_thread.start()

    def handle_new_data(self, metrics: dict):
        ep = metrics.get("episode_current"); total = metrics.get("episode_total")
        if ep is None: return

        if ep < self.last_episode_num: self.reset_plot_data()
        self.last_episode_num = ep

        # Detect run type on first packet
        if ep == 1:
            self.is_marl = 'score0' in metrics and 'score1' in metrics
            self._update_ui_for_mode()

        self._update_window_title(ep, total)
        self._update_status_bar(metrics.get("eta_str", "N/A"), metrics.get("avg_score_100"))

        self.data[Metrics.EPISODE].append(ep)
        self.data[Metrics.AVG_SCORE].append(metrics.get("avg_score_100"))
        self.data[Metrics.AVG_LOSS].append(metrics.get("avg_loss_100"))
        self.data[Metrics.STEPS].append(metrics.get("steps_current"))

        if self.is_marl:
            self.data[Metrics.SCORE].append(None)
            self.data[Metrics.SCORE_A0].append(metrics.get("score0"))
            self.data[Metrics.SCORE_A1].append(metrics.get("score1"))
        else:
            self.data[Metrics.SCORE].append(metrics.get("score"))
            self.data[Metrics.SCORE_A0].append(None)
            self.data[Metrics.SCORE_A1].append(None)

        for key in self.data:
            if len(self.data[key]) > Config.MAX_DATA_POINTS: self.data[key].pop(0)

        self._update_all_curves()

    def _update_all_curves(self):
        style = self.style_combo.currentText()
        for metric, checkbox in self.checkboxes.items():
            if checkbox.isHidden(): continue
            curve = self.curves[metric]; color = COLORS[metric]
            pen = pg.mkPen(color=color, width=2) if style != "Points Only" else None
            symbol = 'o' if style != "Smooth Lines" else None; symbol_size = 4 if style != "Smooth Lines" else 0
            curve.setPen(pen); curve.setSymbol(symbol); curve.setSymbolSize(symbol_size); curve.setSymbolBrush(color)
            if checkbox.isChecked():
                curve.show()
                x_data = [x for x, y in zip(self.data[Metrics.EPISODE], self.data[metric]) if y is not None]
                y_data = [y for y in self.data[metric] if y is not None]
                curve.setData(x_data, y_data)
            else: curve.hide()
        if self.auto_scroll_checkbox.isChecked():
            self.plot_widget.enableAutoRange(axis='y')

    def reset_plot_data(self):
        print("\n--- Plotter data has been reset ---")
        for data_list in self.data.values(): data_list.clear()
        self.last_episode_num = 0; self.is_marl = False
        self._update_window_title(0, 0); self._update_status_bar("N/A", None)
        self._update_ui_for_mode(); self._update_all_curves()

    def _update_ui_for_mode(self):
        self.checkboxes[Metrics.SCORE].setHidden(self.is_marl)
        self.checkboxes[Metrics.SCORE_A0].setHidden(not self.is_marl)
        self.checkboxes[Metrics.SCORE_A1].setHidden(not self.is_marl)

    def _on_legend_visibility_toggled(self): self.legend.setVisible(self.toggle_legend_checkbox.isChecked())
    def _on_auto_scroll_toggled(self): self.plot_widget.getViewBox().enableAutoRange(axis='x', enable=self.auto_scroll_checkbox.isChecked())
    def _update_window_title(self, current: int, total: Optional[int]):
        if total and total > 0: self.setWindowTitle(f"Live Training Metrics - [{current}/{total}]")
        else: self.setWindowTitle(f"Live Training Metrics - [Episode {current}]")

    def _update_status_bar(self, eta: str, avg_score: Optional[float]):
        self.eta_label.setText(f"ETA: {eta}")
        self.avg_score_label.setText(f"Avg Score (100): {avg_score:.2f}" if avg_score is not None else "Avg Score (100): N/A")

    def closeEvent(self, event):
        current_settings = {metric.name: cb.isChecked() for metric, cb in self.checkboxes.items()}
        current_settings["auto_scroll"] = self.auto_scroll_checkbox.isChecked()
        current_settings["plot_style"] = self.style_combo.currentText()
        current_settings["show_legend"] = self.toggle_legend_checkbox.isChecked()
        save_settings(current_settings)
        if self.listener_thread.running:
            self.listener_thread.stop()
        event.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    main_window = LivePlotterWindow()
    main_window.show()
    sys.exit(app.exec())
