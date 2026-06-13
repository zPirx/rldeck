# apps/tui/tabs/game_selection_tab.py

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button, Static
from textual.message import Message

GAME_SELECTION_MENU = {
    'snake': "Snake",
    'tron': "Tron (WIP)",
    'pacman': "Pacman (WIP)"
}

class GameSelectionTab(Static):
    """A widget for selecting the game to work with."""

    class GameSelected(Message):
        """Custom message to be sent when a game is selected."""
        def __init__(self, game_name: str) -> None:
            self.game_name = game_name
            super().__init__()

    def compose(self) -> ComposeResult:
        with Vertical(id="selection-view"):
            yield Static("Select a Game Engine", classes="sub-title")
            for key, label in GAME_SELECTION_MENU.items():
                button = Button(label, id=key, variant="primary")
                if "WIP" in label:
                    button.disabled = True
                    button.tooltip = "Functionality for this game is a work in progress."
                else:
                    button.tooltip = f"Manage and train agents for the {label} game."
                yield button

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Post a message when a valid game button is pressed."""
        if event.button.id and event.button.id in GAME_SELECTION_MENU:
            if not event.button.disabled:
                self.post_message(self.GameSelected(game_name=event.button.id))
