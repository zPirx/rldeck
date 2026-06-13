# apps/tui/tabs/test_tab.py

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import TabbedContent, TabPane, Static

from .benchmark_hub_tab import BenchmarkHubTab

class TestTab(Vertical):
    """A container for all testing and analysis sub-tabs."""

    def compose(self) -> ComposeResult:
        with TabbedContent(id="test_sub_tabs"):
            with TabPane("Benchmark Hub", id="benchmark_hub_pane"):
                yield BenchmarkHubTab()
            with TabPane("PBRS Analyzer", id="pbrs_analyzer_pane", disabled=True):
                yield Static("PBRS Analyzer coming soon...", classes="placeholder-message")
