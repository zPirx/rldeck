# apps/tui/widgets/metrics_plot.py

import collections
from typing import Dict, Deque, List, Tuple, Optional, Any
from textual.app import ComposeResult
from textual.widgets import Static
from textual_plotext import PlotextPlot

class MetricsPlot(Static):
    """
    A high-performance plotting widget using textual-plotext.
    Uses a buffered approach to handle the 'Fast Heartbeat' updates
    without locking up the UI thread.
    """

    DEFAULT_CSS = """
    MetricsPlot {
        height: 1fr;
        min-height: 12;
        padding: 0 1;
        border: round $primary;
        background: $surface;
    }
    #main-chart {
        height: 1fr;
        width: 1fr;
    }
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._max_plot_points = 500
        self._x_axis_data: Deque[float] = collections.deque(maxlen=self._max_plot_points)

        # Internal data storage: name -> (color, deque of values)
        self._series_data: Dict[str, Tuple[str, Deque[Optional[float]]]] = {}
        self._visible_series: Dict[str, bool] = {}

        # Plot state
        self._is_marl_run: bool = False
        self._series_initialized: bool = False
        self._needs_redraw: bool = False

        # Colors for different metrics
        self._colors = ["cyan", "green", "yellow", "red", "magenta"]

    def compose(self) -> ComposeResult:
        """Mount the Plotext canvas."""
        yield PlotextPlot(id="main-chart")

    def on_mount(self) -> None:
        """Start the medium-speed refresh timer (2.5 FPS) to save CPU."""
        self.set_interval(0.4, self._flush_if_dirty)

    def _get_series_names(self) -> List[str]:
        """Determines labels based on single vs multi-agent runs."""
        if self._is_marl_run:
            return ["Score A0", "Score A1", "Avg Sc.", "Avg Loss", "Steps"]
        return ["Score", "Avg Sc.", "Avg Loss", "Steps"]

    def _ensure_series_initialized(self):
        """Creates data deques and sets default visibility if not already done."""
        if self._series_initialized:
            return

        self._series_data.clear()
        names = self._get_series_names()

        for i, name in enumerate(names):
            color = self._colors[i % len(self._colors)]
            self._series_data[name] = (color, collections.deque(maxlen=self._max_plot_points))

            # Default visibility: Only show Avg Score and Loss initially to keep it clean
            if "Avg" in name:
                self._visible_series[name] = True
            else:
                self._visible_series[name] = True # Defaulting all to True for now for visibility

        self._series_initialized = True

    def _flush_if_dirty(self) -> None:
        """Periodic callback that redraws only if new data has arrived."""
        if self._needs_redraw:
            self._needs_redraw = False
            self._update_plot()

    def _update_plot(self) -> None:
        """Clears and rebuilds the Plotext chart with the latest heartbeat data."""
        try:
            plot_widget = self.query_one(PlotextPlot)
        except Exception:
            return

        plt = plot_widget.plt
        plt.clf()

        # Don't draw if we have no data yet
        if not self._x_axis_data or not self._series_initialized:
            plot_widget.refresh()
            return

        plt.title("Performance Metrics")
        plt.xlabel("Episode")
        plt.theme("dark")

        # Iterate through defined series and draw them if toggled 'on'
        for series_name in self._get_series_names():
            if not self._visible_series.get(series_name, False):
                continue

            if series_name not in self._series_data:
                continue

            color, y_data = self._series_data[series_name]

            # Filter out None values to prevent plot crashes
            x_points = [x for i, x in enumerate(self._x_axis_data) if i < len(y_data) and y_data[i] is not None]
            y_points = [y for y in y_data if y is not None]

            if x_points and y_points:
                plt.plot(x_points, y_points, label=series_name, color=color, marker="braille")

        # Apply the update to the terminal
        plot_widget.refresh()

    def update_visibility(self, visibility: Dict[str, bool]) -> None:
        """Sets which plot series are currently visible based on sidebar controls."""
        self._visible_series = {}

        if self._is_marl_run:
            self._visible_series["Score A0"] = visibility.get("score", False)
            self._visible_series["Score A1"] = visibility.get("score", False)
        else:
            self._visible_series["Score"] = visibility.get("score", False)

        self._visible_series["Avg Sc."] = visibility.get("avg_score", False)
        self._visible_series["Avg Loss"] = visibility.get("loss", False)
        self._visible_series["Steps"] = visibility.get("steps", False)

        self._needs_redraw = True

    def reset_plot(self, is_marl: bool) -> None:
        """Clears all data deques for a new run."""
        self._is_marl_run = is_marl
        self._series_initialized = False
        self._series_data.clear()
        self._x_axis_data.clear()
        self._needs_redraw = True

    def add_data_point(self, stats: Dict[str, Any]) -> None:
        """Adds a single episode's worth of data from the heartbeat."""
        ep_current = stats.get("episode_current")
        if ep_current is None:
            return

        # Ensure series are ready for data
        self._ensure_series_initialized()

        self._x_axis_data.append(float(ep_current))

        # Sort the incoming data into the correct deques
        if self._is_marl_run:
            if "score0" in stats: self._series_data["Score A0"][1].append(stats["score0"])
            if "score1" in stats: self._series_data["Score A1"][1].append(stats["score1"])
        else:
            if "score" in stats: self._series_data["Score"][1].append(stats["score"])

        if "avg_score_100" in stats: self._series_data["Avg Sc."][1].append(stats["avg_score_100"])
        if "avg_loss_100" in stats: self._series_data["Avg Loss"][1].append(stats["avg_loss_100"])
        if "steps_current" in stats: self._series_data["Steps"][1].append(stats["steps_current"])

        # Mark for redrawing in the next timer interval
        self._needs_redraw = True
