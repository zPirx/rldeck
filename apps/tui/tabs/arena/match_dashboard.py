# apps/tui/tabs/arena/match_dashboard.py
from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import DataTable, RichLog
from typing import Dict, Any

class MatchDashboard(Vertical):
    """A widget to display match results and logs."""

    def compose(self) -> ComposeResult:
        self.border_title = "Match Dashboard"
        with Horizontal(id="arena-dashboard-content"):
            with Vertical(id="arena-results-area"):
                yield DataTable(id="results_table", zebra_stripes=True)
            with Vertical(id="arena-log-area"):
                yield RichLog(id="match_log", wrap=True, markup=True, highlight=True)

    def on_mount(self) -> None:
        table = self.query_one(DataTable)
        table.add_column("Game", key="game", width=6)
        table.add_column("Winner", key="winner")
        table.add_column("Score", key="score")
        table.add_column("Steps", key="steps", width=7)
        self.query_one(RichLog).write("[dim]Setup a match and click 'Start'...[/dim]")

    def add_log_line(self, line: str):
        self.query_one(RichLog).write(line)

    def add_result_row(self, result: Dict[str, Any]):
        self.query_one(DataTable).add_row(
            str(result['game']), result['winner'], result['score'], str(result['steps'])
        )

    def clear(self):
        self.query_one(DataTable).clear()
        self.query_one(RichLog).clear()
