# qt_ui/main_window.py

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QMainWindow, QTabWidget, QWidget

from qt_ui.tabs.run_setup_tab import RunSetupTab
from qt_ui.tabs.live_session_tab import LiveSessionTab
from qt_ui.tabs.arena_tab import ArenaTab
from qt_ui.tabs.llm_copilot_tab import LLMCopilotTab
from qt_ui.tabs.settings_tab import SettingsTab

class MainWindow(QMainWindow):
    closing = pyqtSignal()

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Snake Game AI")
        self.setGeometry(100, 100, 1200, 800)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # Create instances of the tabs
        self.run_setup_tab = RunSetupTab()
        self.live_session_tab = LiveSessionTab()
        self.arena_tab = ArenaTab()
        self.llm_copilot_tab = LLMCopilotTab()
        self.settings_tab = SettingsTab()

        # Add tabs to the QTabWidget
        self.tabs.addTab(self.run_setup_tab, "Run Setup")
        self.tabs.addTab(self.live_session_tab, "Live Session")
        self.tabs.addTab(self.arena_tab, "Arena")
        self.tabs.addTab(self.llm_copilot_tab, "LLM Co-pilot")
        self.tabs.addTab(self.settings_tab, "Settings")

    def closeEvent(self, event):
        """Emits a signal when the window is about to close."""
        self.closing.emit()
        super().closeEvent(event)
