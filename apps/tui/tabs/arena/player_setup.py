# apps/tui/tabs/arena/player_setup.py

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Label
from textual.message import Message
from typing import Dict, Any, List, Optional

from .checkpoint_selector import CheckpointSelector
from .player_type_selector import PlayerTypeSelector

class PlayerSetupWidget(Vertical):
    """Container for configuring a single player's type and selected agent."""

    class PlayerConfigChanged(Message):
        """Posted when this player's configuration changes."""
        def __init__(self, player_id: int, config: Dict[str, Any]):
            super().__init__()
            self.player_id = player_id
            self.config = config

    def __init__(self, player_id: int, **kwargs):
        super().__init__(**kwargs)
        self.player_id = player_id
        self.player_type = "ai"
        self.selected_agent_path: Optional[str] = None

    def compose(self) -> ComposeResult:
        yield Label(f"Player {self.player_id+1}")
        yield CheckpointSelector(id=f"checkpoint_selector_{self.player_id}")
        yield PlayerTypeSelector(id=f"player_type_selector_{self.player_id}")

    def on_player_type_selector_player_type_changed(self, event: PlayerTypeSelector.PlayerTypeChanged) -> None:
        self.player_type = event.player_type
        # Keep checkpoint list active if AI or Lookahead is selected
        self.query_one(CheckpointSelector).disabled = (self.player_type not in ["ai", "lookahead"])
        self._post_config_changed()

    def on_checkpoint_selector_checkpoint_selected(self, event: CheckpointSelector.CheckpointSelected) -> None:
        self.selected_agent_path = event.agent_path
        self._post_config_changed()

    def _post_config_changed(self):
        self.post_message(self.PlayerConfigChanged(self.player_id, self.get_config()))

    def get_config(self) -> Dict[str, Any]:
        """Returns the current configuration based on the widget states."""
        return {
            "type": self.player_type,
            "agent_path": self.selected_agent_path if self.player_type in["ai", "lookahead"] else None,
        }

    def set_config(self, config: Dict[str, Any]):
        """Applies a loaded configuration to the UI widgets."""
        self.player_type = config.get("type", "ai")
        self.selected_agent_path = config.get("agent_path")

        # Update PlayerTypeSelector
        type_selector = self.query_one(PlayerTypeSelector)
        type_selector.selected_type = self.player_type
        type_selector._update_header_styles()

        # Update CheckpointSelector
        checkpoint_selector = self.query_one(CheckpointSelector)
        checkpoint_selector.disabled = (self.player_type not in ["ai", "lookahead"])
        checkpoint_selector.selected_path = self.selected_agent_path
        checkpoint_selector._update_selection_markers()

    def populate_agent_list(self, agents_data: List[Dict[str, Any]]):
        self.query_one(CheckpointSelector).populate_table(agents_data)
