# qt_ui/tabs/live_session_tab.py

import re
from typing import List
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QGroupBox,
    QFormLayout,
    QPushButton,
    QTextEdit,
    QLabel,
    QLineEdit,
    QSplitter,
    QProgressBar,
    QCheckBox,
)
from qt_ui.widgets.pyqtgraph_plot import PyQtGraphPlot

class LiveSessionTab(QWidget):
    """
    UI for monitoring a live training session.
    """
    stop_requested = pyqtSignal()
    plot_visibility_changed = pyqtSignal(str, bool)

    def __init__(self, parent=None):
        super().__init__(parent)

        # --- Layouts ---
        main_splitter = QSplitter()
        main_layout = QHBoxLayout(self)
        main_layout.addWidget(main_splitter)

        # --- Left Panel (Plot, Progress, Logs) ---
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # Vertical splitter for plot and logs
        top_bottom_splitter = QSplitter(Qt.Orientation.Vertical)
        
        self.plot_widget = PyQtGraphPlot()
        self.progress_bar = QProgressBar()
        
        log_container = QWidget()
        log_layout = QVBoxLayout(log_container)
        log_layout.setContentsMargins(0, 0, 0, 0)
        log_layout.addWidget(QLabel("Live Log"))
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setFontFamily("monospace")
        log_layout.addWidget(self.log_view)

        top_bottom_splitter.addWidget(self.plot_widget)
        top_bottom_splitter.addWidget(log_container)
        top_bottom_splitter.setSizes([600, 200])

        left_layout.addWidget(top_bottom_splitter)
        left_layout.addWidget(self.progress_bar)

        # --- Right Panel (Controls and KPIs) ---
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(10, 0, 10, 0)

        run_controls_group = QGroupBox("Run Controls")
        run_controls_layout = QVBoxLayout(run_controls_group)
        self.stop_button = QPushButton("Stop Process")
        self.stop_button.setStyleSheet("background-color: #f44336; color: white;")
        run_controls_layout.addWidget(self.stop_button)

        self.plot_controls_group = QGroupBox("Plot Controls")
        self.plot_controls_layout = QVBoxLayout(self.plot_controls_group)
        self.plot_checkboxes = {}

        kpi_group = QGroupBox("Key Performance Indicators")
        self.kpi_layout = QFormLayout(kpi_group)
        self.kpi_widgets = {}

        # Add new KPI widgets
        self.kpi_widgets["high_score"] = self._create_kpi_line_edit()
        self.kpi_widgets["elapsed_time"] = self._create_kpi_line_edit()
        self.kpi_widgets["remaining_time"] = self._create_kpi_line_edit()

        self.kpi_layout.addRow("High Score:", self.kpi_widgets["high_score"])
        self.kpi_layout.addRow("Elapsed Time:", self.kpi_widgets["elapsed_time"])
        self.kpi_layout.addRow("Remaining Time:", self.kpi_widgets["remaining_time"])

        right_layout.addWidget(run_controls_group)
        right_layout.addWidget(self.plot_controls_group)
        right_layout.addWidget(kpi_group)
        right_layout.addStretch()

        main_splitter.addWidget(left_panel)
        main_splitter.addWidget(right_panel)
        main_splitter.setSizes([750, 250])

        self.stop_button.clicked.connect(self.stop_requested)

    def _create_kpi_line_edit(self) -> QLineEdit:
        line_edit = QLineEdit("N/A")
        line_edit.setReadOnly(True)
        line_edit.setStyleSheet("color: black; background-color: #f0f0f0; border: none;")
        return line_edit

    def _convert_rich_text_to_html(self, text: str) -> str:
        """
        Converts custom rich text tags (e.g., [bright_cyan]...[/]) to HTML.
        """
        tag_map = {
            'bold': {'open': '<strong>', 'close': '</strong>'},
            'dim': {'open': '<span style="opacity: 0.6;">', 'close': '</span>'},
            'bright_cyan': {'open': '<span style="color: #00FFFF;">', 'close': '</span>'},
            'bright_green': {'open': '<span style="color: #00FF00;">', 'close': '</span>'},
            'yellow': {'open': '<span style="color: yellow;">', 'close': '</span>'},
            'red': {'open': '<span style="color: red;">', 'close': '</span>'},
        }

        def replace_tag(match):
            tag_name = match.group(1)
            is_closing = match.group(2) == '/'
            
            if tag_name in tag_map:
                return tag_map[tag_name]['close'] if is_closing else tag_map[tag_name]['open']
            return ''

        html_text = re.sub(r'\[(/?)([a-zA-Z_]+)\]', replace_tag, text)
        html_text = html_text.replace('[/]', '')
        return html_text

    def add_log_line(self, text: str):
        """Appends a new, cleaned and formatted line to the log view."""
        html_text = self._convert_rich_text_to_html(text)
        self.log_view.append(html_text.strip())

    def update_kpi(self, name: str, value):
        """Updates or creates a KPI widget."""
        if name not in self.kpi_widgets:
            self.kpi_widgets[name] = self._create_kpi_line_edit()
            self.kpi_layout.addRow(f"{name.replace('_', ' ').title()}:", self.kpi_widgets[name])
        
        if isinstance(value, float):
            self.kpi_widgets[name].setText(f"{value:.4f}")
        else:
            self.kpi_widgets[name].setText(str(value))

    def update_plot_controls(self, metrics: List[str]):
        """Creates checkboxes for plottable metrics."""
        for name in metrics:
            if name not in self.plot_checkboxes:
                checkbox = QCheckBox(name)
                checkbox.setChecked(True)
                checkbox.toggled.connect(lambda checked, n=name: self.plot_visibility_changed.emit(n, checked))
                self.plot_controls_layout.addWidget(checkbox)
                self.plot_checkboxes[name] = checkbox

    def update_progress(self, current_episode: int, total_episodes: int):
        if total_episodes > 0:
            self.progress_bar.setRange(0, total_episodes)
            self.progress_bar.setValue(current_episode)
            self.progress_bar.setFormat(f"Episode {current_episode} / {total_episodes}")

    def reset_view(self):
        self.log_view.clear()
        self.plot_widget.clear_plot()
        for i in reversed(range(self.kpi_layout.count())):
            item = self.kpi_layout.itemAt(i)
            if item is not None:
                widget = item.widget()
                if widget is not None:
                    widget.setParent(None)
        for checkbox in self.plot_checkboxes.values():
            checkbox.setParent(None)
        self.kpi_widgets.clear()
        self.plot_checkboxes.clear()
        self.progress_bar.reset()
        self.progress_bar.setFormat("Waiting for run...")
