# apps/tui/widgets/action_controls.py
import os
import sys
import subprocess
from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Button
from textual.message import Message

class ActionControls(Vertical):
    class FinishOnHighScoreToggled(Message):
        def __init__(self, enabled: bool): super().__init__(); self.enabled = enabled
    class FinishRun(Message): pass
    class InterruptRun(Message): pass
    class ContinueRun(Message): pass
    class LaunchPlotter(Message): pass
    class OpenFolder(Message): pass
    class SaveSummaryLog(Message): pass

    def compose(self) -> ComposeResult:
        self.border_title = "Session Controls"
        with Vertical(classes="control-panel-body"):
            yield Button("🏆 Finish on High Score", id="btn-toggle-finish-on-hs")
            yield Button("🛑 Finish Run", id="btn-finish-run", variant="warning")
            yield Button("⚡ Interrupt Now", id="btn-interrupt-run", variant="error")
            yield Button("▶️ Continue Run", id="btn-continue-run", variant="success", disabled=True)
            yield Button("💾 Save Summary Log", id="btn-save-summary", variant="success")
            yield Button("📈 Open Live Plotter", id="btn-launch-plotter", variant="primary")
            yield Button("📂 Open Run Folder", id="btn-open-folder")

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "btn-toggle-finish-on-hs":
            is_active = event.button.variant == "success"
            event.button.variant = "default" if is_active else "success"
            self.post_message(self.FinishOnHighScoreToggled(enabled=not is_active))
        elif event.button.id == "btn-finish-run": self.post_message(self.FinishRun())
        elif event.button.id == "btn-continue-run": self.post_message(self.ContinueRun())
        elif event.button.id == "btn-interrupt-run": self.post_message(self.InterruptRun())
        elif event.button.id == "btn-launch-plotter": self.post_message(self.LaunchPlotter())
        elif event.button.id == "btn-save-summary": self.post_message(self.SaveSummaryLog())
        elif event.button.id == "btn-open-folder":
            path = getattr(self.app, "current_run_output_dir", None)
            if not path or not os.path.exists(path):
                path = os.path.abspath(os.path.join(os.getcwd(), "output", "snake", "single_agent"))

            if os.path.exists(path):
                try:
                    if sys.platform == "win32": os.startfile(path)
                    elif sys.platform == "darwin": subprocess.Popen(["open", path])
                    else: subprocess.Popen(["xdg-open", path])
                except Exception as e:
                    self.app.notify(f"Could not open folder: {e}", severity="error")
            else:
                self.app.notify(f"Run folder not found at {path}", severity="error")

    def set_run_active_state(self, active: bool):
        for bid in["#btn-finish-run", "#btn-interrupt-run", "#btn-toggle-finish-on-hs", "#btn-save-summary"]:
            self.query_one(bid).disabled = not active
        self.query_one("#btn-continue-run").disabled = True

    def set_run_completed_state(self, can_continue: bool):
        for bid in["#btn-finish-run", "#btn-interrupt-run", "#btn-toggle-finish-on-hs", "#btn-save-summary"]:
            self.query_one(bid).disabled = True
        self.query_one("#btn-continue-run").disabled = not can_continue
