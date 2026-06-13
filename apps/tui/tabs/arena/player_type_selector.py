# apps/tui/tabs/arena/player_type_selector.py
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import DataTable
from textual.message import Message
from rich.text import Text

class PlayerTypeSelector(Horizontal):
    """
    A compact, single-line selector that uses DataTable headers as clickable buttons.
    """
    class PlayerTypeChanged(Message):
        def __init__(self, player_type: str):
            super().__init__()
            self.player_type = player_type

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.selected_type = "ai"

        # --- NEW: Added lookahead ---
        self.options = ["ai", "lookahead", "human", "none"]
        self.labels = ["AI Agent", "AI (Lookahead)", "Human", "None"]

    def compose(self) -> ComposeResult:
        yield DataTable(id="player-type-table")

    def on_mount(self) -> None:
        self._update_header_styles()
        self.tooltip = "AI (Lookahead): Evaluates future states (MCTS-style) up to 3 steps ahead using the agent's Q-values to avoid traps." 

    def _update_header_styles(self):
        table = self.query_one(DataTable)
        table.clear(columns=True)

        new_columns =[]
        for i, label_text in enumerate(self.labels):
            option_id = self.options[i]
            if option_id == self.selected_type:
                styled_label = Text(f"✓ {label_text}", style="bold on primary")
            else:
                styled_label = Text(label_text)
            new_columns.append(styled_label)

        table.add_columns(*new_columns)

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected) -> None:
        clicked_index = event.column_index
        if clicked_index is None or not (0 <= clicked_index < len(self.options)):
            return

        clicked_id = self.options[clicked_index]

        if clicked_id and clicked_id != self.selected_type:
            self.selected_type = clicked_id
            self._update_header_styles()
            self.post_message(self.PlayerTypeChanged(player_type=self.selected_type))
