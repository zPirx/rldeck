# src/training/metrics_manager.py
import numpy as np
import collections
import math
from typing import Any, Dict, List, Optional
from src.training.events import TrainingEvent


class TrainingMetricsManager:
    """Calculates and formats metrics for the UI and logs."""

    def __init__(self, trainer_config: Any, is_marl: bool, num_agents: int, metrics_queue=None, raw_metrics_path: str = None):
        self.trainer_config = trainer_config
        self.is_marl = is_marl
        self.num_agents = num_agents
        self.smoothing_window = self.trainer_config.smoothing_window
        self._metrics_queue = metrics_queue   # mp.Queue; used by _emit_log
        self._raw_metrics_path = raw_metrics_path  # path to metrics_raw.jsonl
        self._initialize_deques()
        self.all_episode_summaries: List[Dict[str, Any]] = []
        self.termination_reason_counts: collections.Counter = collections.Counter()
        self.session_best_score_overall_any_agent: float = -math.inf
        self._last_ep_time: float = 0.0
        self._steps_per_sec: float = 0.0
        self._termination_counts: dict = {}
        self.session_max_steps: int = -1
        self.new_high_score_achieved_this_ep = False

        import time
        self.ep_timestamps: collections.deque = collections.deque(maxlen=100)
        self.ep_timestamps.append(time.monotonic())

        # Wall-clock tracking for steps/sec over intervals
        self._interval_start_time: float = 0.0
        self._interval_start_steps: int  = 0
        self._total_env_steps: int = 0

    def _initialize_deques(self):
        self.steps_deque = collections.deque(maxlen=self.smoothing_window)
        self.scores_agent0_deque = collections.deque(maxlen=self.smoothing_window)
        self.avg_loss_deque = collections.deque(maxlen=self.smoothing_window)
        self.episode_durations_deque = collections.deque(
            maxlen=max(20, self.smoothing_window // 5)
        )
        self.score_history_for_delta = collections.deque(
            maxlen=self.smoothing_window * 2
        )
        if self.is_marl:
            self.scores_agent1_deque = collections.deque(maxlen=self.smoothing_window)

    def process_episode_summary(self, episode_summary: Dict[str, Any], duration: float):
        self.new_high_score_achieved_this_ep = False
        import time
        now = time.monotonic()
        self.ep_timestamps.append(now)

        loss_val = episode_summary.get("avg_loss")
        if loss_val is not None and not np.isnan(loss_val):
            self.avg_loss_deque.append(float(loss_val))

        eps = episode_summary.get("epsilon_at_ep_start")
        steps = episode_summary.get("steps", 0)
        self._total_env_steps += steps

        lightweight_summary = {
            "ep":      episode_summary.get("episode_num_trainer"),
            "steps":   steps,
            "score":   episode_summary.get("score", episode_summary.get("score_agent0", 0.0)),
            "loss":    loss_val,
            "epsilon": float(eps) if isinstance(eps, (int, float)) else eps,
            "term":    episode_summary.get("termination_reason", "unknown"),
        }

        if self.is_marl:
            lightweight_summary["score1"] = episode_summary.get("score_agent1", 0.0)
            lightweight_summary["winner"] = episode_summary.get("winner")

        self.all_episode_summaries.append(lightweight_summary)
        self.episode_durations_deque.append(duration)
        self.steps_deque.append(steps)
        self.termination_reason_counts[lightweight_summary["term"]] += 1

        s0 = lightweight_summary["score"]
        self.scores_agent0_deque.append(s0)
        self.score_history_for_delta.append(s0)

        current_max = s0
        if self.is_marl:
            s1 = lightweight_summary["score1"]
            self.scores_agent1_deque.append(s1)
            current_max = max(s0, s1)

        if current_max > self.session_best_score_overall_any_agent:
            self.session_best_score_overall_any_agent = current_max
            self.new_high_score_achieved_this_ep = True

        self.session_max_steps = max(self.session_max_steps, steps)

    def get_interval_summary(self, interval_size: int) -> str:
        """
        Returns a rich one-line interval summary suitable for the log terminal.
        Format:
          Eps 41-50 | Avg: 3.21 (+0.41) | Max: 7 | Loss: 0.0031 |
          Avg Steps: 142 | Steps/s: 312 | Deaths: 87% | ε: 0.412
        """
        import time
        m = self._calculate_interval_metrics(interval_size)
        if not m:
            return "Gathering data..."

        ds = f"+{m['score_delta']:.2f}" if m['score_delta'] >= 0 else f"{m['score_delta']:.2f}"

        # Steps/sec over the interval window using wall clock
        now = time.monotonic()
        if self._interval_start_time > 0:
            dt = now - self._interval_start_time
            step_delta = self._total_env_steps - self._interval_start_steps
            sps = step_delta / dt if dt > 0 else self._steps_per_sec
        else:
            sps = self._steps_per_sec
        self._interval_start_time  = now
        self._interval_start_steps = self._total_env_steps

        data = self.all_episode_summaries[-interval_size:]
        total_eps = len(data)

        terms = collections.Counter(ep.get("term", "unknown") for ep in data)
        wall = (terms.get("wall_collision", 0) / total_eps) * 100 if total_eps else 0
        self_col = (terms.get("self_collision", 0) / total_eps) * 100 if total_eps else 0
        timeout = (terms.get("timeout", 0) / total_eps) * 100 if total_eps else 0

        # Latest epsilon
        eps_val = data[-1].get("epsilon") if data else None
        eps_str = f"{eps_val:.3f}" if isinstance(eps_val, float) else "N/A"

        # Curriculum stage
        curr = data[-1].get("curriculum_stage") if data else None
        curr_str = f" | Curr: {curr}" if curr is not None else ""

        summary_line = (
            f"Eps {m['start_ep']}-{m['end_ep']} | "
            f"Avg: {m['avg_score']:.2f} ({ds}) | "
            f"Max: {m['max_score']} | "
            f"Loss: {m['avg_loss']:.4f} | "
            f"Steps/s: {sps:.0f} | "
            f"Deaths: W:{wall:.0f}% S:{self_col:.0f}% T:{timeout:.0f}% | "
            f"ε: {eps_str}"
            f"{curr_str}"
        )
        self._emit_log("summary", summary_line)
        return summary_line

    def _calculate_interval_metrics(
        self, interval_size: int, start_index: int = -1
    ) -> Optional[Dict[str, Any]]:
        if start_index == -1:
            data = self.all_episode_summaries[-interval_size:]
        else:
            data = self.all_episode_summaries[start_index: start_index + interval_size]
        if not data:
            return None
        scores = [ep.get("score", 0.0) for ep in data]
        prev_start = (
            start_index - interval_size if start_index != -1 else -2 * interval_size
        )
        prev_data = (
            self.all_episode_summaries[prev_start:start_index]
            if start_index != -1
            else self.all_episode_summaries[prev_start:-interval_size]
        )
        avg_score_prev = (
            np.mean([ep.get("score", 0.0) for ep in prev_data]) if prev_data else 0.0
        )
        losses = [ep.get("loss") for ep in data if ep.get("loss") is not None]
        return {
            "start_ep":   data[0]["ep"],
            "end_ep":     data[-1]["ep"],
            "avg_score":  float(np.mean(scores)),
            "max_score":  int(np.max(scores)),
            "score_delta": float(np.mean(scores) - avg_score_prev),
            "avg_loss":   float(np.mean(losses)) if losses else 0.0,
            "avg_steps":  float(np.mean([ep.get("steps", 0) for ep in data])),
        }

    def set_run_config_cache(self, full_run_config: dict) -> None:
        """Cache static config values for inclusion in metric payloads."""
        rs = full_run_config.get("game_setup", {}).get("ruleset_settings", {})
        hp = full_run_config.get("agent", {}).get("hyperparameters", {})
        if not isinstance(hp, dict):
            hp = {}
        training = full_run_config.get("training", {})
        self._run_config_cache = {
            "reward_food":           rs.get("reward_food"),
            "reward_death":          rs.get("reward_death"),
            "reward_step":           rs.get("reward_step"),
            "reward_closer":         rs.get("reward_closer"),
            "reward_further":        rs.get("reward_further"),
            "gamma":                 hp.get("gamma"),
            "learning_rate":         hp.get("learning_rate"),
            "n_step":                hp.get("n_step"),
            "train_frequency_steps": training.get("train_frequency_steps"),
        }

    # ------------------------------------------------------------------
    # Structured log emission
    # ------------------------------------------------------------------

    # ── Structured log emission ───────────────────────────────────────────────

    def _emit_log(self, kind: str, message: str) -> None:
        """Push a validated TrainingEvent to the metrics queue. Never raises."""
        if self._metrics_queue is None:
            return
        try:
            ev = TrainingEvent.log(kind=kind, message=message)  # type: ignore[arg-type]
            self._metrics_queue.put_nowait(ev.to_wire())
        except Exception:
            pass

    def build_metric_payload(
        self, episode_summary: Dict[str, Any], target_total_episodes: int
    ) -> Dict[str, Any]:
        import time as _time

        avg_score_0 = float(np.mean(self.scores_agent0_deque)) if self.scores_agent0_deque else 0.0
        avg_loss    = float(np.mean(self.avg_loss_deque))       if self.avg_loss_deque     else 0.0
        score_delta = 0.0
        if len(self.score_history_for_delta) >= self.smoothing_window:
            hist = list(self.score_history_for_delta)
            score_delta = (
                np.mean(hist[-self.smoothing_window:])
                - np.mean(hist[: self.smoothing_window])
            )

        eps         = episode_summary.get("epsilon_at_ep_start")
        avg_steps_100 = float(np.mean(self.steps_deque)) if self.steps_deque else 0.0

        # Steps/sec from wall clock (averaged over rolling window)
        now = _time.monotonic()
        steps_now = episode_summary.get("steps", 0)

        if not hasattr(self, "_sps_history"):
            self._sps_history = collections.deque(maxlen=self.smoothing_window)

        self._sps_history.append((now, self._total_env_steps))

        if len(self._sps_history) > 1:
            old_t, old_s = self._sps_history[0]
            dt = now - old_t
            ds = self._total_env_steps - old_s

            if dt > 0.5:
                # Stable calculation over the window
                self._steps_per_sec = ds / dt
            elif self._last_ep_time > 0 and steps_now > 0 and self._steps_per_sec == 0:
                # Fast fallback for the very first few episodes before 0.5s elapses
                dt_fast = now - self._last_ep_time
                if dt_fast > 0.01:
                    self._steps_per_sec = steps_now / dt_fast

        self._last_ep_time = now

        # Termination counts
        term = episode_summary.get("termination_reason", "unknown")
        if term:
            self._termination_counts[term] = self._termination_counts.get(term, 0) + 1

        if self.is_marl:
            avg_s1 = float(np.mean(self.scores_agent1_deque)) if self.scores_agent1_deque else 0.0
            avg_score_for_eff = (avg_score_0 + avg_s1) / 2.0
        else:
            avg_score_for_eff = avg_score_0

        sample_efficiency = (
            (avg_score_for_eff / avg_steps_100 * 1000) if avg_steps_100 > 0 else 0.0
        )

        data: Dict[str, Any] = {
            "episode_current":  episode_summary["episode_num_trainer"],
            "episode_total":    target_total_episodes,
            "max_score_run":    self.session_best_score_overall_any_agent,
            "eta_str":          self._calculate_eta_str(
                episode_summary["episode_num_trainer"], target_total_episodes
            ),
            "steps_current":    episode_summary.get("steps", 0),
            "avg_steps_100":    avg_steps_100,
            "max_steps_run":    self.session_max_steps,
            "termination_reason": episode_summary.get("termination_reason", "unknown"),
            "steps_per_sec":    round(self._steps_per_sec, 1),
            "buffer_size":      episode_summary.get("buffer_size", 0),
            "termination_counts": dict(self._termination_counts),
            "score_delta":      score_delta,
            "avg_loss_100":     avg_loss,
            "epsilon":          float(eps) if isinstance(eps, (int, float)) else eps,
            "sample_efficiency": sample_efficiency,
            "curriculum_stage":  episode_summary.get("curriculum_stage"),
            "curriculum_start_length": episode_summary.get("curriculum_start_length"),
        }

        if self.is_marl:
            avg_s1 = float(np.mean(self.scores_agent1_deque)) if self.scores_agent1_deque else 0.0
            data.update({
                "score0":       episode_summary.get("score_agent0", 0.0),
                "score1":       episode_summary.get("score_agent1", 0.0),
                "avg_score_100": (avg_score_0 + avg_s1) / 2.0,
                "winner":       episode_summary.get("winner"),
            })
        else:
            data.update({
                "score":        episode_summary.get("score", 0.0),
                "avg_score_100": avg_score_0,
            })

        if hasattr(self, "_run_config_cache"):
            data.update({k: v for k, v in self._run_config_cache.items() if v is not None})

        log_line = self.get_human_readable_log(data)
        data["formatted_log_line"] = log_line
        # Emit structured log entry at the call site (kind known here)
        if data["episode_current"] > 0:
            self._emit_log("episode", log_line)
            self._append_raw_metrics(data)
        return data

    def _append_raw_metrics(self, data: Dict[str, Any]) -> None:
        """Append a single episode row to metrics_raw.jsonl (append-only)."""
        if not self._raw_metrics_path:
            return
        try:
            import json as _json
            from src.training.events import _safe
            row = {
                "ep":        data.get("episode_current"),
                "score":     data.get("score", data.get("score0")),
                "avg_score": data.get("avg_score_100"),
                "loss":      data.get("avg_loss_100"),
                "epsilon":   data.get("epsilon"),
                "steps":     data.get("steps_current"),
                "sps":       data.get("steps_per_sec"),
            }
            with open(self._raw_metrics_path, "a", encoding="utf-8") as f:
                f.write(_json.dumps(_safe(row)) + "\n")
        except Exception:
            pass

    def get_human_readable_log(self, d: Dict[str, Any]) -> str:
        ep, total = d["episode_current"], d["episode_total"]
        term      = d.get("termination_reason", "??").replace("_", " ").title()
        eps       = d.get("epsilon")
        eps_str   = f"{eps:.3f}" if isinstance(eps, (int, float)) else "N/A"
        sps       = d.get("steps_per_sec", 0)

        if self.is_marl:
            return (
                f"Ep {ep}/{total} | Score: {int(d['score0'])},{int(d['score1'])} | "
                f"Avg: {d['avg_score_100']:.1f} | Term: {term}"
            )

        return (
            f"Ep {ep}/{total} | "
            f"Score: {int(d['score'])} | "
            f"Avg: {d['avg_score_100']:.2f} | "
            f"Loss: {d['avg_loss_100']:.4f} | "
            f"ε: {eps_str} | "
            f"Stp: {d['steps_current']} | "
            f"Term: {term}"
        )

    def _calculate_eta_str(self, current: int, total: int) -> str:
        if current >= total:
            return "N/A"
        if len(self.ep_timestamps) < 2:
            return "Calculating..."
        elapsed      = self.ep_timestamps[-1] - self.ep_timestamps[0]
        eps_in_queue = len(self.ep_timestamps) - 1
        if elapsed <= 0 or eps_in_queue <= 0:
            return "Calculating..."
        avg_ep_duration = elapsed / eps_in_queue
        rem_sec = int(avg_ep_duration * (total - current))
        if rem_sec < 60:
            return f"{rem_sec}s"
        m, s = divmod(rem_sec, 60)
        h, m = divmod(m, 60)
        return f"{h}h {m:02d}m" if h > 0 else f"{m}m {s:02d}s"

    def get_all_interval_summaries(self, size: int):
        return [
            self._calculate_interval_metrics(size, i)
            for i in range(0, len(self.all_episode_summaries), size)
            if self._calculate_interval_metrics(size, i)
        ]

    def get_final_run_summary_for_tui(self, duration: float) -> str:
        h, rem = divmod(int(duration), 3600)
        m, s   = divmod(rem, 60)
        return (
            f"Duration: {h}h {m}m {s}s | "
            f"Max Score: {self.session_best_score_overall_any_agent:.0f}"
        )

    def get_all_episode_data_for_summary(self):
        return self.all_episode_summaries

    def get_termination_reason_counts(self):
        return self.termination_reason_counts

    def get_metrics_state_for_checkpoint(self):
        return {}

    def load_metrics_state(self, state):
        pass
