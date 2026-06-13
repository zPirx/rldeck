# apps/tui/tabs/output_tab.py
from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll, Grid
from textual.widgets import Input, Checkbox, Select, Label
from textual import on
from typing import Dict, Any, List

from ..ui.view_models import ConfigViewModel

# Specific resolutions for saved videos
VIDEO_RESOLUTIONS = [
    ("Original (Grid x 16px)", "Original"),
    ("160x160", "160x160"),
    ("320x320", "320x320"),
    ("640x640", "640x640"),
    ("800x800", "800x800"),
]

class OutputSettingsTab(Vertical):
    """A tab for managing all training output and saving settings."""

    def __init__(self, view_model: ConfigViewModel, **kwargs):
        super().__init__(**kwargs)
        self.view_model = view_model

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            with Vertical(id="video_saving_group", classes="settings-group") as vs:
                vs.border_title = "Video Saving (Final & Interim)"
                with Grid(classes="settings-grid-complex"):
                    yield Label("Saved Video Resolution:", classes="label-full-width")
                    yield Select(VIDEO_RESOLUTIONS, id="video_resolution_select", allow_blank=False, value="Original")

                    yield Checkbox("Save Interval Snapshot Videos", id="save_interim_videos_chk", value=False)
                    yield Input(placeholder="e.g., 500", id="video_interval_input", type="integer")

                    yield Checkbox("Save 'Best Of' Videos at Run End", id="save_final_videos_chk", value=True)

            with Vertical(id="checkpoint_saving_group", classes="settings-group") as vs:
                # ... (Checkpoint saving group remains unchanged)
                vs.border_title = "Checkpoint Saving"
                with Grid(classes="settings-grid-complex"):
                    yield Checkbox("Save Interim Checkpoints", id="save_interim_checkpoints_chk", value=False)
                    yield Input(placeholder="e.g., 500", id="checkpoint_interval_input", type="integer")
                    yield Checkbox("Save Final Checkpoint at Run End", id="save_final_checkpoint_chk", value=True)

            with Vertical(id="summary_log_group", classes="settings-group") as vs:
                 # ... (Summary log group remains unchanged)
                vs.border_title = "Summary Log Saving & Sampling"
                with Grid(classes="settings-grid-complex"):
                    yield Checkbox("Save Interim Summary Logs", id="save_interim_summaries_chk", value=False)
                    yield Input(placeholder="e.g., 100", id="summary_log_interval_episodes_input", type="integer")

            with Vertical(id="run_management_group", classes="settings-group") as vs:
                # ... (Run management group remains unchanged)
                vs.border_title = "Run Continuation & Cleanup"
                with Vertical(classes="checkbox-container"):
                    yield Checkbox("Overwrite outputs when resuming a run", id="overwrite_on_resume_chk", value=False, tooltip="If unchecked, resuming creates a new folder. If checked, it overwrites the original.")
                    yield Checkbox("Delete run folder on 'Interrupt Now'", id="delete_on_interrupt_chk", value=True, tooltip="Automatically cleans up failed/cancelled runs.")

    # Use on_mount instead of update_dynamic_options since options are now static
    def on_mount(self):
        pass

    @on(Checkbox.Changed)
    def on_checkbox_changed(self, event: Checkbox.Changed) -> None:
        if event.checkbox.id == "save_interim_videos_chk":
            self.query_one("#video_interval_input").disabled = not event.value
        elif event.checkbox.id == "save_interim_checkpoints_chk":
            self.query_one("#checkpoint_interval_input").disabled = not event.value
        elif event.checkbox.id == "save_interim_summaries_chk":
            self.query_one("#summary_log_interval_episodes_input").disabled = not event.value

    def get_settings(self) -> Dict[str, Any]:
        try:
            video_interval = int(self.query_one("#video_interval_input").value)
            checkpoint_interval = int(self.query_one("#checkpoint_interval_input").value)
            summary_interval = int(self.query_one("#summary_log_interval_episodes_input").value)
        except (ValueError, TypeError):
            video_interval, checkpoint_interval, summary_interval = 500, 500, 100
            self.app.notify("Invalid interval value, using default.", severity="warning")

        return {
            "output_resolution_str": self.query_one("#video_resolution_select").value,
            "save_final_videos": self.query_one("#save_final_videos_chk").value,
            "save_interim_videos": self.query_one("#save_interim_videos_chk").value,
            "video_interval": video_interval,
            "save_final_checkpoint": self.query_one("#save_final_checkpoint_chk").value,
            "save_interim_checkpoints": self.query_one("#save_interim_checkpoints_chk").value,
            "checkpoint_interval_episodes": checkpoint_interval,
            "save_interim_summaries": self.query_one("#save_interim_summaries_chk").value,
            "summary_log_interval_episodes": summary_interval,
            "overwrite_on_resume": self.query_one("#overwrite_on_resume_chk").value,
            "delete_on_interrupt": self.query_one("#delete_on_interrupt_chk").value,
        }

    def set_settings(self, settings: Dict[str, Any]):
        # self.update_dynamic_options() # Removed

        # Ensure the value is valid, otherwise default
        saved_res = settings.get("output_resolution_str", "Original")
        valid_values = [opt[1] for opt in VIDEO_RESOLUTIONS]
        self.query_one("#video_resolution_select").value = saved_res if saved_res in valid_values else "Original"

        self.query_one("#save_final_videos_chk").value = settings.get("save_final_videos", True)
        self.query_one("#save_interim_videos_chk").value = settings.get("save_interim_videos", False)
        self.query_one("#video_interval_input").value = str(settings.get("video_interval", 500))
        self.query_one("#save_final_checkpoint_chk").value = settings.get("save_final_checkpoint", True)
        self.query_one("#save_interim_checkpoints_chk").value = settings.get("save_interim_checkpoints", False)
        self.query_one("#checkpoint_interval_input").value = str(settings.get("checkpoint_interval_episodes", 500))
        self.query_one("#save_interim_summaries_chk").value = settings.get("save_interim_summaries", False)
        self.query_one("#summary_log_interval_episodes_input").value = str(settings.get("summary_log_interval_episodes", 100))
        self.query_one("#overwrite_on_resume_chk").value = settings.get("overwrite_on_resume", False)
        self.query_one("#delete_on_interrupt_chk").value = settings.get("delete_on_interrupt", True)

        # Set disabled states
        self.query_one("#video_interval_input").disabled = not self.query_one("#save_interim_videos_chk").value
        self.query_one("#checkpoint_interval_input").disabled = not self.query_one("#save_interim_checkpoints_chk").value
        self.query_one("#summary_log_interval_episodes_input").disabled = not self.query_one("#save_interim_summaries_chk").value
