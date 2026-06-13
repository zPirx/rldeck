# apps/tui/widgets/run_controls.py
from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import Button, Static, Input
from textual.message import Message
from textual.reactive import reactive

class RunControls(Vertical):
    total_episodes = reactive(0)
    current_episodes = reactive(0)

    class TotalEpisodesChanged(Message):
        def __init__(self, new_total: int) -> None:
            super().__init__(); self.new_total = new_total

    def compose(self) -> ComposeResult:
        self.border_title = "Run Progress"
        with Vertical(classes="control-panel-body"):
            yield Static("0 / 0 Eps", id="episode-counter-display")
            with Horizontal(id="episode-step-container"):
                yield Button("-", id="dec-eps-step", classes="step-btn")
                yield Input(value="500", id="episode-step-input", type="integer")
                yield Button("+", id="inc-eps-step", classes="step-btn")

    def _update_display(self) -> None:
        display = self.query_one("#episode-counter-display", Static)
        total_str = str(self.total_episodes) if self.total_episodes > 0 else "∞"
        display.update(f"[b]{self.current_episodes}[/] / {total_str} Eps")

    def watch_total_episodes(self, new_total: int):
        self._update_display()
        self.post_message(self.TotalEpisodesChanged(new_total))

    def watch_current_episodes(self, new_current: int): self._update_display()

    def on_button_pressed(self, event: Button.Pressed):
        try: step = int(self.query_one("#episode-step-input", Input).value)
        except: step = 100
        if event.button.id == "dec-eps-step": self.total_episodes = max(self.current_episodes, self.total_episodes - step)
        elif event.button.id == "inc-eps-step": self.total_episodes += step

    def set_controls_disabled(self, d: bool):
        for b in self.query(Button): b.disabled = d
        self.query_one("#episode-step-input", Input).disabled = d
