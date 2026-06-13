# qt_ui/main.py

import sys
import os

# This ensures the script can be run from anywhere, by adding the project root to the Python path.
# The project root is the parent directory of 'qt_ui'.
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from PyQt6.QtWidgets import QApplication

from qt_ui.main_window import MainWindow
from qt_ui.main_window_logic import MainWindowLogic

def main():
    """
    The main entry point for the PyQt6 application.
    """
    app = QApplication(sys.argv)

    # The base path is the project root.
    base_path = project_root

    main_view = MainWindow()
    # The controller needs a reference to the view to connect signals
    # and a base_path to find project files (configs, etc.)
    main_controller = MainWindowLogic(main_window=main_view, base_path=base_path)
    
    main_view.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
