# apps/tui/widgets/__init__.py

# This file marks the directory as a Python package.

# Corrected imports: KPIWidget is the main widget in kpi_panel now.
# KPIMetric and KPIStatic were removed during refactoring.
from .kpi_panel import KPIPanel, KPIWidget
from .plot_controls import PlotControls
from .run_controls import RunControls
