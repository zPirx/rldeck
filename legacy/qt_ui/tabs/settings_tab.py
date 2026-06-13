# qt_ui/tabs/settings_tab.py

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QGroupBox,
    QFormLayout,
    QLineEdit,
    QPushButton,
    QLabel,
)

class SettingsTab(QWidget):
    """
    UI for configuring global application settings.
    """
    settings_saved = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)

        # --- Layouts ---
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)

        # --- LLM Settings ---
        llm_group = QGroupBox("LLM Co-pilot Settings")
        llm_layout = QFormLayout(llm_group)

        self.llm_endpoint_input = QLineEdit()
        self.llm_api_key_input = QLineEdit()
        self.llm_api_key_input.setEchoMode(QLineEdit.EchoMode.Password)

        llm_layout.addRow("API Endpoint URL:", self.llm_endpoint_input)
        llm_layout.addRow("API Key (Optional):", self.llm_api_key_input)

        # --- Save Button ---
        self.save_button = QPushButton("Save Settings")

        # --- Assembly ---
        main_layout.addWidget(llm_group)
        main_layout.addStretch()
        main_layout.addWidget(self.save_button)
        self.setLayout(main_layout)

        # --- Connections ---
        self.save_button.clicked.connect(self.settings_saved)

    def get_settings(self) -> dict:
        """Returns a dictionary of the current settings."""
        return {
            "llm_endpoint": self.llm_endpoint_input.text(),
            "llm_api_key": self.llm_api_key_input.text(),
        }

    def set_settings(self, settings: dict):
        """Populates the input fields from a settings dictionary."""
        self.llm_endpoint_input.setText(settings.get("llm_endpoint", "http://localhost:8080/completion"))
        self.llm_api_key_input.setText(settings.get("llm_api_key", ""))
