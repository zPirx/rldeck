# qt_ui/widgets/pyqtgraph_plot.py

import pyqtgraph as pg
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from collections import deque

class PyQtGraphPlot(QWidget):
    def __init__(self, title="Metrics Plot", parent=None):
        super().__init__(parent)
        self.plot_widget = pg.PlotWidget()
        self.plot_widget.setBackground('k')
        self.plot_widget.setTitle(title, color='w', size='12pt')
        self.plot_widget.showGrid(x=True, y=True)
        self.plot_widget.addLegend()

        self.curves = {}
        # A more pleasant and distinct color palette
        self.colors = [
            (31, 119, 180),  # Blue
            (255, 127, 14),  # Orange
            (44, 160, 44),   # Green
            (214, 39, 40),   # Red (less prominent, but still available)
            (148, 103, 189), # Purple
            (140, 86, 75),   # Brown
            (227, 119, 194), # Pink
            (188, 189, 34),  # Olive
            (23, 190, 207)   # Cyan
        ]

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.plot_widget)
        self.setLayout(layout)

    def update_series(self, name, x_val, y_val):
        """Updates a data series. If the series doesn't exist, it's created."""
        if name not in self.curves:
            self._add_series(name)
        
        self.curves[name]['x'].append(x_val)
        self.curves[name]['y'].append(y_val)
        self.curves[name]['plot'].setData(self.curves[name]['x'], self.curves[name]['y'])

    def _add_series(self, name):
        """Private method to add a new series to the plot."""
        if name not in self.curves:
            color = self.colors[len(self.curves) % len(self.colors)]
            pen = pg.mkPen(color=color, width=1) # Thinner line
            self.curves[name] = {
                'plot': self.plot_widget.plot(pen=pen, name=name),
                'x': deque(maxlen=2000),
                'y': deque(maxlen=2000),
                'visible': True
            }

    def set_series_visibility(self, name, visible):
        """Shows or hides a specific series."""
        if name in self.curves:
            if visible:
                self.curves[name]['plot'].show()
            else:
                self.curves[name]['plot'].hide()
            self.curves[name]['visible'] = visible

    def clear_plot(self):
        self.plot_widget.clear()
        self.plot_widget.addLegend()
        self.curves = {}
