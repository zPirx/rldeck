# qt_ui/tabs/arena_tab.py

from PyQt6.QtCore import pyqtSignal, Qt, QTimer
from PyQt6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QGroupBox,
    QPushButton,
    QLabel,
    QTextBrowser,
    QFormLayout,
    QComboBox,
    QStackedWidget,
    QSpinBox,
    QSizePolicy
)
from pathlib import Path

# New dedicated widget for embedding the game render
from qt_ui.widgets.pygame_widget import PygameWidget

class ArenaTab(QWidget):
    """
    UI for loading agents/players, running matches, and viewing results.
    """
    load_agent_requested = pyqtSignal(int)
    start_match_requested = pyqtSignal(int)
    stop_match_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.player_widgets = []
        main_layout = QHBoxLayout(self)

        # --- Left Panel: Player Setup ---
        setup_panel = QVBoxLayout()
        for i in range(2):
            player_group, widgets = self._create_player_group(i + 1)
            setup_panel.addWidget(player_group)
            self.player_widgets.append(widgets)

        # --- Center Panel: Game View ---
        game_view_panel = QVBoxLayout()
        self.game_render_widget = PygameWidget()
        self.game_render_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        game_view_panel.addWidget(QLabel("Live Match View"))
        game_view_panel.addWidget(self.game_render_widget, 1) # Give it stretch factor

        # --- Right Panel: Controls & Results ---
        controls_results_panel = QVBoxLayout()

        controls_group = QGroupBox("Match Controls")
        controls_layout = QFormLayout(controls_group)
        self.num_games_spinbox = QSpinBox()
        self.num_games_spinbox.setRange(1, 1000)
        self.num_games_spinbox.setValue(10)
        self.start_match_button = QPushButton("Start Match Series")
        self.stop_match_button = QPushButton("Stop Match Series")
        self.stop_match_button.setEnabled(False)
        self.stop_match_button.setStyleSheet("background-color: #f44336; color: white;")
        controls_layout.addRow("Number of Games:", self.num_games_spinbox)
        controls_layout.addRow(self.start_match_button)
        controls_layout.addRow(self.stop_match_button)

        results_group = QGroupBox("Results")
        results_layout = QVBoxLayout(results_group)
        self.results_view = QTextBrowser()
        self.results_view.setPlaceholderText("Match results will be displayed here...")
        results_layout.addWidget(self.results_view)

        controls_results_panel.addWidget(controls_group)
        controls_results_panel.addWidget(results_group, 1)

        # --- Assembly ---
        main_layout.addLayout(setup_panel, 1)
        main_layout.addLayout(game_view_panel, 2) # Give more space to game view
        main_layout.addLayout(controls_results_panel, 1)

        # --- Connections ---
        self.start_match_button.clicked.connect(self._on_start_clicked)
        self.stop_match_button.clicked.connect(self.stop_match_requested)

    def _on_start_clicked(self):
        num_games = self.num_games_spinbox.value()
        self.start_match_requested.emit(num_games)

    def _create_player_group(self, player_num: int) -> tuple[QGroupBox, dict]:
        """Factory method to create a configuration group for a player."""
        group_box = QGroupBox(f"Player {player_num}")
        layout = QFormLayout(group_box)

        type_combo = QComboBox()
        type_combo.addItems(["AI Agent", "Human Player", "Random Baseline"])

        # Use a QStackedWidget to show/hide the load button and info
        load_stack = QStackedWidget()
        load_button = QPushButton("Load Agent Package...")
        info_label = QLabel("No agent loaded.")
        info_label.setWordWrap(True)
        load_stack.addWidget(load_button)
        load_stack.addWidget(info_label)

        layout.addRow("Player Type:", type_combo)
        layout.addRow("Agent:", load_stack)

        widgets = {
            "type_combo": type_combo,
            "load_stack": load_stack,
            "load_button": load_button,
            "info_label": info_label
        }

        # --- Connections for this specific player group ---
        type_combo.currentTextChanged.connect(
            lambda text, p_num=player_num: self._on_player_type_changed(p_num, text)
        )
        load_button.clicked.connect(lambda _, p_num=player_num: self.load_agent_requested.emit(p_num))

        return group_box, widgets

    def _on_player_type_changed(self, player_num: int, player_type: str):
        """Shows or hides the 'Load Agent' button based on player type."""
        widgets = self.player_widgets[player_num - 1]
        stack = widgets["load_stack"]
        info_label = widgets["info_label"]

        if player_type == "AI Agent":
            stack.setCurrentWidget(widgets["load_button"])
            info_label.setText("No agent loaded.") # Reset info label
        else:
            stack.setCurrentWidget(info_label)
            info_label.setText(f"Type: {player_type}")

    def get_player_setup(self) -> list:
        """Returns the configuration for both players."""
        setups = []
        for i in range(2):
            widgets = self.player_widgets[i]
            setups.append({
                "type": widgets["type_combo"].currentText(),
            })
        return setups

    def set_agent_info(self, player_num: int, path: str):
        """Updates the info label for a loaded AI agent."""
        widgets = self.player_widgets[player_num - 1]
        stack = widgets["load_stack"]
        info_label = widgets["info_label"]

        # Show last few parts of the path for conciseness
        short_path = f".../{'/'.join(Path(path).parts[-2:])}"
        info_label.setText(short_path)
        stack.setCurrentWidget(info_label)

    def set_results_text(self, text: str):
        """Sets the HTML content of the results view."""
        self.results_view.setHtml(text)

    def set_match_running(self, is_running: bool):
        """Enables/disables controls based on match state."""
        self.start_match_button.setEnabled(not is_running)
        self.stop_match_button.setEnabled(is_running)
        for widgets in self.player_widgets:
            widgets["type_combo"].setEnabled(not is_running)
            widgets["load_button"].setEnabled(not is_running)
