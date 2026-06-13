# apps/tui/tabs/analyze_tab.py

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Static

class AnalyzeTab(Vertical):
    """A placeholder tab for future analysis and evaluation tools."""

    def compose(self) -> ComposeResult:
        yield Static("Analysis & Evaluation Hub", classes="sub-title")
        yield Static(
            "This section will contain tools for comparing runs, plotting multiple experiments, "
            "and sending agents to the Arena.",
            classes="placeholder-message"
        )
