# qt_ui/tabs/run_setup_tab.py

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QStandardItemModel, QStandardItem
from PyQt6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QTreeView,
    QGroupBox,
    QFormLayout,
    QPushButton,
    QTextEdit,
    QLabel,
    QSplitter,
    QSpinBox,
    QCheckBox,
)

class RunSetupTab(QWidget):
    """
    UI for configuring and launching a single training run.
    """
    preset_selected = pyqtSignal(str)
    episodes_changed = pyqtSignal(int)
    log_interval_changed = pyqtSignal(int)
    video_interval_changed = pyqtSignal(int)
    only_save_final_changed = pyqtSignal(bool)
    launch_training_requested = pyqtSignal()
    save_preset_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)

        # --- Layouts ---
        main_layout = QHBoxLayout(self)
        splitter = QSplitter()
        main_layout.addWidget(splitter)

        # --- Left Panel (Controls) ---
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)

        # Preset Selector
        preset_group = QGroupBox("Preset Selection")
        preset_layout = QVBoxLayout(preset_group)
        self.preset_tree_view = QTreeView()
        self.preset_tree_model = QStandardItemModel()
        self.preset_tree_view.setModel(self.preset_tree_model)
        self.preset_tree_view.setHeaderHidden(True)
        preset_layout.addWidget(self.preset_tree_view)
        
        # Episode Controls
        episode_control_group = QGroupBox("Trainer Episodes")
        episode_control_group_layout = QFormLayout(episode_control_group)
        
        self.episodes_spinbox = QSpinBox()
        self.episodes_spinbox.setRange(1, 10000000)
        self.episodes_spinbox.setSingleStep(10)
        self.episodes_spinbox.setValue(1000)

        episode_buttons_layout = QHBoxLayout()
        self.ep_minus_1000_btn = QPushButton("-1000")
        self.ep_minus_100_btn = QPushButton("-100")
        self.ep_plus_100_btn = QPushButton("+100")
        self.ep_plus_1000_btn = QPushButton("+1000")
        
        episode_buttons_layout.addWidget(self.ep_minus_1000_btn)
        episode_buttons_layout.addWidget(self.ep_minus_100_btn)
        episode_buttons_layout.addWidget(self.episodes_spinbox)
        episode_buttons_layout.addWidget(self.ep_plus_100_btn)
        episode_buttons_layout.addWidget(self.ep_plus_1000_btn)

        episode_control_group_layout.addRow("Total Episodes:", episode_buttons_layout)

        # Logging & Video Settings
        logging_video_group = QGroupBox("Logging & Video Settings")
        logging_video_layout = QFormLayout(logging_video_group)

        self.log_interval_spinbox = QSpinBox()
        self.log_interval_spinbox.setRange(1, 10000000)
        self.log_interval_spinbox.setValue(50)
        logging_video_layout.addRow("Log Interval (Episodes):", self.log_interval_spinbox)

        self.video_interval_spinbox = QSpinBox()
        self.video_interval_spinbox.setRange(0, 10000000) # 0 for no interval saving
        self.video_interval_spinbox.setValue(0)
        logging_video_layout.addRow("Video Save Interval (Episodes):", self.video_interval_spinbox)

        self.only_save_final_checkbox = QCheckBox("Only Save Final Logs/Videos")
        logging_video_layout.addRow(self.only_save_final_checkbox)

        # Action Buttons
        buttons_layout = QHBoxLayout()
        self.save_preset_button = QPushButton("Save Preset")
        self.launch_button = QPushButton("Launch Training")
        self.launch_button.setStyleSheet("background-color: #4CAF50; color: white;")
        buttons_layout.addWidget(self.save_preset_button)
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.launch_button)

        left_layout.addWidget(preset_group)
        left_layout.addWidget(episode_control_group)
        left_layout.addWidget(logging_video_group)
        left_layout.addStretch()
        left_layout.addLayout(buttons_layout)

        # --- Right Panel (Live Preview) ---
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.addWidget(QLabel("Live Configuration Preview (YAML)"))
        self.live_preview_text = QTextEdit()
        self.live_preview_text.setReadOnly(True)
        self.live_preview_text.setFontFamily("monospace")
        right_layout.addWidget(self.live_preview_text)

        # --- Assembly ---
        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setSizes([450, 550])

        # --- Connections ---
        self.preset_tree_view.selectionModel().selectionChanged.connect(self.on_preset_selection_changed)
        self.episodes_spinbox.valueChanged.connect(self.episodes_changed)
        self.log_interval_spinbox.valueChanged.connect(self.log_interval_changed)
        self.video_interval_spinbox.valueChanged.connect(self.video_interval_changed)
        self.only_save_final_checkbox.toggled.connect(self.only_save_final_changed)
        self.launch_button.clicked.connect(self.launch_training_requested)
        self.save_preset_button.clicked.connect(self.save_preset_requested)

        self.ep_minus_1000_btn.clicked.connect(lambda: self.episodes_spinbox.setValue(max(1, self.episodes_spinbox.value() - 1000)))
        self.ep_minus_100_btn.clicked.connect(lambda: self.episodes_spinbox.setValue(max(1, self.episodes_spinbox.value() - 100)))
        self.ep_plus_100_btn.clicked.connect(lambda: self.episodes_spinbox.setValue(self.episodes_spinbox.value() + 100))
        self.ep_plus_1000_btn.clicked.connect(lambda: self.episodes_spinbox.setValue(self.episodes_spinbox.value() + 1000))

    def on_preset_selection_changed(self, selected, deselected):
        """Emits the path of the selected preset file."""
        if not selected.indexes():
            return
        index = selected.indexes()[0]
        item = self.preset_tree_model.itemFromIndex(index)
        if item and item.data():
            self.preset_selected.emit(item.data())

    def populate_presets(self, presets_dict: dict):
        """Populates the QTreeView with discovered presets."""
        self.preset_tree_model.clear()
        root_item = self.preset_tree_model.invisibleRootItem()
        self._populate_tree(root_item, presets_dict)

    def _populate_tree(self, parent_item, data):
        """Recursively populates the preset tree."""
        for key, value in data.items():
            item = QStandardItem(key)
            item.setEditable(False)
            if isinstance(value, dict):
                self._populate_tree(item, value)
            else:
                item.setData(value)
            parent_item.appendRow(item)

    def update_live_preview(self, config_yaml: str):
        """Updates the live preview text edit without losing scroll position."""
        v_scroll_bar = self.live_preview_text.verticalScrollBar()
        v_scroll_value = v_scroll_bar.value()
        
        self.live_preview_text.setText(config_yaml)
        
        v_scroll_bar.setValue(v_scroll_value)

    def set_episodes(self, value: int):
        """Programmatically sets the value of the episodes spinbox."""
        self.episodes_spinbox.blockSignals(True)
        self.episodes_spinbox.setValue(value)
        self.episodes_spinbox.blockSignals(False)

    def set_log_interval(self, value: int):
        """
        Programmatically sets the value of the log interval spinbox.
        """
        self.log_interval_spinbox.blockSignals(True)
        self.log_interval_spinbox.setValue(value)
        self.log_interval_spinbox.blockSignals(False)

    def set_video_interval(self, value: int):
        """
        Programmatically sets the value of the video interval spinbox.
        """
        self.video_interval_spinbox.blockSignals(True)
        self.video_interval_spinbox.setValue(value)
        self.video_interval_spinbox.blockSignals(False)

    def set_only_save_final(self, checked: bool):
        """
        Programmatically sets the state of the 'only save final' checkbox.
        """
        self.only_save_final_checkbox.blockSignals(True)
        self.only_save_final_checkbox.setChecked(checked)
        self.only_save_final_checkbox.blockSignals(False)

    def get_expanded_items(self) -> list[str]:
        """
        Traverses the tree and returns a list of paths for all expanded items.
        """
        expanded_paths = []
        model = self.preset_tree_model
        
        def traverse(parent_index, current_path):
            for row in range(model.rowCount(parent_index)):
                index = model.index(row, 0, parent_index)
                if self.preset_tree_view.isExpanded(index):
                    item_text = model.data(index)
                    path = f"{current_path}/{item_text}" if current_path else item_text
                    expanded_paths.append(path)
                    traverse(index, path)

        traverse(self.preset_tree_view.rootIndex(), "")
        return expanded_paths

    def set_expanded_items(self, expanded_paths: list[str]):
        """
        Expands all items in the tree whose path matches an entry in the list.
        """
        if not expanded_paths:
            self.preset_tree_view.expandToDepth(0)
            return
            
        model = self.preset_tree_model

        def traverse(parent_index, current_path):
            for row in range(model.rowCount(parent_index)):
                index = model.index(row, 0, parent_index)
                item_text = model.data(index)
                path = f"{current_path}/{item_text}" if current_path else item_text
                if path in expanded_paths:
                    self.preset_tree_view.expand(index)
                    traverse(index, path)
        
        traverse(self.preset_tree_view.rootIndex(), "")
