# qt_ui/widgets/pygame_widget.py

import os
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import pyqtSignal

class PygameWidget(QWidget):
    """
    A QWidget that can host a Pygame display.
    """
    # Signal to pass keyboard events up to the logic controller
    key_pressed = pyqtSignal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_PaintOnScreen)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)

        # Set the environment variable to tell Pygame to render in this widget
        os.environ['SDL_WINDOWID'] = str(int(self.winId()))

    def keyPressEvent(self, event):
        """Forward key press events."""
        self.key_pressed.emit(event)

    def paintEngine(self):
        # We override the paint engine to prevent Qt from trying to draw over Pygame
        return None
