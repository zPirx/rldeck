# apps/tui/widgets/live_tuning_controls.py
from typing import Optional
from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import Input, Label, Static
from textual.message import Message
from textual import events
from textual.timer import Timer

class TuningInput(Input):
    """Input supporting mouse wheel and explicit selection behavior."""
    def __init__(self, target: str, **kwargs):
        super().__init__(**kwargs)
        self.target = target
        self._debounce_timer: Optional[Timer] = None
        self.step_sizes = {
            "total_episodes": 100,
            "summary_log_interval_episodes": 50,
            "learning_rate": 0.0001,
            "epsilon": 0.01,
            "gamma": 0.01,
            "train_frequency_steps": 1,
            "max_steps_food_factor": 0.1,
            "reward_food": 1.0,
            "reward_death": 1.0,
            "reward_step": 0.01,
            "reward_closer": 0.01,
            "reward_further": 0.01,
            "n_step": 1,
            "curriculum_stage": 1
        }

    def on_mouse_scroll_up(self, event: events.MouseScrollUp) -> None:
        self._adjust_value(1)
        event.stop()

    def on_mouse_scroll_down(self, event: events.MouseScrollDown) -> None:
        self._adjust_value(-1)
        event.stop()

    def _adjust_value(self, direction: int):
        try:
            text_val = self.value.strip()
            try: base_val = float(text_val) if text_val else float(self.placeholder)
            except ValueError: base_val = 0.0

            step = self.step_sizes.get(self.target, 0.1)
            new_val = base_val + (direction * step)

            if self.target == "n_step" and new_val < 1: new_val = 1.0
            if self.target == "summary_log_interval_episodes" and new_val < 1: new_val = 1.0
            if self.target == "curriculum_stage" and new_val < -1: new_val = -1.0

            if step >= 1.0: self.value = str(int(new_val))
            elif step < 0.001: self.value = f"{new_val:.4f}"
            else: self.value = f"{new_val:.2f}"

            if self._debounce_timer: self._debounce_timer.stop()
            self._debounce_timer = self.set_timer(0.6, self._trigger_submit)
        except: pass

    def _trigger_submit(self):
        self.post_message(self.Submitted(self, self.value))

class TuningRow(Horizontal):
    def __init__(self, label_text: str, target: str, placeholder: str):
        super().__init__(classes="compact-tuning-row")
        self.label_text = label_text
        self.target = target
        self.placeholder_text = placeholder

    def compose(self) -> ComposeResult:
        yield Label(self.label_text, classes="tuning-label")
        yield TuningInput(target=self.target, placeholder=self.placeholder_text, classes="tuning-input")

class LiveTuningControls(Vertical):
    class TuningUpdateRequested(Message):
        def __init__(self, target: str, value: float):
            super().__init__(); self.target = target; self.value = value

    def compose(self) -> ComposeResult:
        self.border_title = "Hyperparameter Tuning"
        with Vertical(classes="control-panel-body"):
            yield Static("Progress: 0 / 0 Eps", id="tuning-progress-display", classes="tuning-progress-line")
            yield Static("Curriculum: Disabled", id="tuning-curriculum-display", classes="tuning-progress-line")

            yield TuningRow("Target Eps:", "total_episodes", "-")
            yield TuningRow("Log Interval:", "summary_log_interval_episodes", "-")
            yield TuningRow("Learning Rate:", "learning_rate", "-")
            yield TuningRow("Epsilon:", "epsilon", "-")
            yield TuningRow("Gamma:", "gamma", "-")
            yield TuningRow("N-Step Returns:", "n_step", "-")
            yield TuningRow("Curriculum Stage:", "curriculum_stage", "-")
            yield TuningRow("Train Freq:", "train_frequency_steps", "-")
            yield TuningRow("Max Steps Factor:", "max_steps_food_factor", "-")
            yield TuningRow("Rew: Food:", "reward_food", "-")
            yield TuningRow("Rew: Death:", "reward_death", "-")
            yield TuningRow("Rew: Step:", "reward_step", "-")
            yield TuningRow("Rew: Closer:", "reward_closer", "-")
            yield TuningRow("Rew: Further:", "reward_further", "-")

    def sync_placeholders_with_config(self):
        try:
            view_model = self.app.view_model
            config = view_model.live_config_dict
            if not config: return

            values = {
                "total_episodes": view_model._get_nested_dict(config, "training.num_episodes"),
                "summary_log_interval_episodes": view_model._get_nested_dict(config, "training.summary_log_interval_episodes"),
                "learning_rate": view_model._get_nested_dict(config, "agent.hyperparameters.learning_rate"),
                "epsilon": view_model._get_nested_dict(config, "agent.hyperparameters.epsilon_start"),
                "gamma": view_model._get_nested_dict(config, "agent.hyperparameters.gamma"),
                "n_step": view_model._get_nested_dict(config, "agent.hyperparameters.n_step"),
                "train_frequency_steps": view_model._get_nested_dict(config, "training.train_frequency_steps"),
                "max_steps_food_factor": view_model._get_nested_dict(config, "game_setup.ruleset_settings.max_steps_food_factor"),
                "reward_food": view_model._get_nested_dict(config, "game_setup.ruleset_settings.reward_food"),
                "reward_death": view_model._get_nested_dict(config, "game_setup.ruleset_settings.reward_death"),
                "reward_step": view_model._get_nested_dict(config, "game_setup.ruleset_settings.reward_step"),
                "reward_closer": view_model._get_nested_dict(config, "game_setup.ruleset_settings.reward_closer"),
                "reward_further": view_model._get_nested_dict(config, "game_setup.ruleset_settings.reward_further"),
            }

            for inp in self.query(TuningInput):
                if inp.target in values and values[inp.target] is not None:
                    val = values[inp.target]
                    if isinstance(val, float):
                        val_str = f"{val:.5f}".rstrip('0').rstrip('.') if abs(val) < 0.01 else str(val)
                    else:
                        val_str = str(val)
                    inp.placeholder = val_str
        except Exception: pass

    def update_progress(self, current: int, total: int):
        try:
            self.query_one("#tuning-progress-display", Static).update(f"Progress:[b]{current}[/] / {total} Eps")
            self.query("TuningInput").first().placeholder = str(total)
        except: pass

    def update_curriculum_display(self, stage: Optional[int], start_length: Optional[int]):
        try:
            display = self.query_one("#tuning-curriculum-display", Static)
            if stage is None or stage < 0:
                display.update("Curriculum: [dim]Disabled[/dim]")
                for inp in self.query(TuningInput):
                    if inp.target == "curriculum_stage": inp.placeholder = "-1"
            else:
                display.update(f"Curriculum: [b]Stage {stage}[/] (Length: {start_length})")
                for inp in self.query(TuningInput):
                    if inp.target == "curriculum_stage": inp.placeholder = str(stage)
        except: pass

    def on_input_submitted(self, event: Input.Submitted):
        if not isinstance(event.control, TuningInput): return
        try:
            val = float(event.value)
            self.post_message(self.TuningUpdateRequested(event.control.target, val))
            event.control.value = ""
            event.control.placeholder = str(val)
        except ValueError: self.app.notify("Must be a number", severity="error")

    def set_controls_disabled(self, disabled: bool):
        for inp in self.query(TuningInput): inp.disabled = disabled
