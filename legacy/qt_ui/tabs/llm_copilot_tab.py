# qt_ui/tabs/llm_copilot_tab.py

from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QTextEdit,
    QLineEdit,
    QPushButton,
    QHBoxLayout,
)

class LLMCopilotTab(QWidget):
    """
    UI for interacting with the LLM Co-pilot.
    """
    prompt_submitted = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        # --- Layouts ---
        main_layout = QVBoxLayout(self)
        input_layout = QHBoxLayout()

        # --- Widgets ---
        self.chat_history = QTextEdit()
        self.chat_history.setReadOnly(True)

        self.prompt_input = QLineEdit()
        self.prompt_input.setPlaceholderText("Ask the AI to perform an action...")
        
        self.send_button = QPushButton("Send")

        # --- Assembly ---
        input_layout.addWidget(self.prompt_input)
        input_layout.addWidget(self.send_button)

        main_layout.addWidget(self.chat_history, 1) # Give chat history more stretch
        main_layout.addLayout(input_layout)

        # --- Connections ---
        self.send_button.clicked.connect(self._emit_prompt)
        self.prompt_input.returnPressed.connect(self._emit_prompt)

    def _emit_prompt(self):
        """Emits the prompt signal and clears the input."""
        prompt_text = self.prompt_input.text().strip()
        if prompt_text:
            self.add_message("User", prompt_text)
            self.prompt_submitted.emit(prompt_text)
            self.prompt_input.clear()

    def add_message(self, sender: str, text: str):
        """
        Appends a message to the chat history with simple HTML formatting.
        """
        text_with_br = text.replace('\n', '<br>')
        formatted_text = f"<b>{sender}:</b> {text_with_br}"
        self.chat_history.append(formatted_text)

    def clear_chat(self):
        """
        Clears the chat history.
        """
        self.chat_history.clear()
