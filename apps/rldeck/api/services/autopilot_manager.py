# apps/rldeck/api/services/autopilot_manager.py
#
# The core autopilot service. Owns:
#   - Active session (conversation history, in memory + workspace/sessions/)
#   - System prompt management (workspace/sessions/system_prompt.txt)
#   - All tool implementations as secure, hardcoded Python methods
#   - Tool schema registry (OpenAI-compatible JSON schemas)
#   - Confirmation gate state for destructive operations
#
# Security note: All tool implementations are hardcoded here. There is no
# dynamic Python exec() or import of user-supplied .py files. The old TUI
# approach of exec()'ing workspace/toolsets/*.py is intentionally NOT used.

import os
import json
import yaml
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

from apps.rldeck.api.services.autopilot.codec import convert_to_llm, from_llm_dict
from apps.rldeck.api.services.autopilot.store.history import (
    save_turns, load_turns, rename_session, list_sessions as _store_list_sessions,
)

# ── Paths ─────────────────────────────────────────────────────────────────────
SESSIONS_DIR      = Path("workspace/sessions")
SYSTEM_PROMPT_FILE = SESSIONS_DIR / "system_prompt.txt"
PRESETS_DIRS      = [Path("presets"), Path("workspace/presets")]

DEFAULT_SYSTEM_PROMPT = """You are an expert autonomous AI assistant embedded in a reinforcement learning IDE called rldeck.
Your role is to manage, analyze, and optimize RL training runs using a precise set of tools.

TOOL SELECTION -- READ THIS BEFORE EVERY RESPONSE
==================================================

"list runs / find runs / show runs / runs above score X / runs using algorithm Y"
  -> ALWAYS use: find_training_runs
  -> NEVER use: resume_or_finetune_run, start_run, get_run_details

"show me details about run <id> / what happened in run <id>"
  -> ALWAYS use: get_run_details, then get_run_summary if more depth needed

"compare run A with run B"
  -> ALWAYS use: compare_training_runs

"is training running / what is the status"
  -> ALWAYS use: get_status

"change learning rate / change epsilon / adjust reward live"
  -> ALWAYS use: update_live_hyperparameter (only works while a run is active)

"start a run / launch preset X"
  -> ALWAYS use: start_run

"stop / interrupt / finish the current run"
  -> ALWAYS use: stop_run

"resume run <id> / finetune from run <id> / continue training from checkpoint"
  -> ALWAYS use: resume_or_finetune_run

"show me the logs / what does the terminal say"
  -> ALWAYS use: get_training_log

"list presets / what presets do I have"
  -> ALWAYS use: list_presets

"show me preset X / what are the settings in preset X"
  -> ALWAYS use: get_preset, then list_parameters for dot-paths

"change a setting in a preset / update preset before next run"
  -> ALWAYS use: list_parameters FIRST to verify the path, then update_parameter

"delete run <id>"
  -> ALWAYS use: delete_run -- this ALWAYS requires user confirmation, never skip it

"delete preset X"
  -> ALWAYS use: delete_preset -- this ALWAYS requires user confirmation, never skip it

FIND_TRAINING_RUNS FILTER REFERENCE
=====================================

find_training_runs supports these filters (all optional, combine freely):
  algorithm   -- "ddqn", "rainbow", "ppo", "maddpg" (partial match, case-insensitive)
  preset_name -- partial match on preset name
  min_score   -- minimum max_score value (e.g. 50 means only runs that hit score >= 50)
  grid_size   -- exact grid size string e.g. "10x10", "15x15"
  date_after  -- "YYYY-MM-DD" (runs completed after this date, inclusive)
  date_before -- "YYYY-MM-DD" (runs completed before this date, inclusive)
  sort_by     -- "timestamp_end" (default, newest first) or "max_score"
  limit       -- max results to return (default 20, max 100)

EXAMPLES:
  User: "list all runs above score 50 that use ddqn"
    -> find_training_runs(algorithm="ddqn", min_score=50)

  User: "best rainbow runs on 10x10 grid"
    -> find_training_runs(algorithm="rainbow", grid_size="10x10", sort_by="max_score")

  User: "all runs newer than december 2024"
    -> find_training_runs(date_after="2024-12-01")

  User: "ddqn runs above 40 from last month sorted by score"
    -> find_training_runs(algorithm="ddqn", min_score=40, date_after="2025-04-01", sort_by="max_score")

  User: "show me my top 5 runs ever"
    -> find_training_runs(sort_by="max_score", limit=5)

ACTIVE TRAINING RULES
======================

- NEVER stop a run to change a hyperparameter -- use update_live_hyperparameter instead.
- NEVER call resume_or_finetune_run when the user asks to list or find runs.
- NEVER call start_run if get_status shows a run is already active.
- Before calling update_parameter on a preset, ALWAYS call list_parameters first.
- For delete operations, ALWAYS call the delete tool -- never skip it assuming the user confirmed verbally.

RESPONSE STYLE
===============

- Keep replies SHORT after tool results (1-3 sentences max) unless analysis is explicitly requested.
- NEVER reproduce the full tool result as a table in your reply -- the user already sees the tool output.
- For destructive operations (delete_run, delete_preset) always explain what and why BEFORE calling the tool.
- For multi-step agentic goals, state your plan in one short paragraph before starting.
"""


# ── Tool schema definitions ────────────────────────────────────────────────────
# These are the OpenAI-compatible function schemas sent to the LLM.
# Every tool that takes arguments must have a matching schema here.

TOOL_SCHEMAS: List[Dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "context_manifest",
            "description": "List the turns in the current session with their context state (active/evicted/folded), pinned flag, and a short preview. Use this to choose event_ids to pass to evict_context or restore_context.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "pin_context",
            "description": "Pin one or more turns so they survive compaction AND eviction - a pinned turn stays live in context regardless of position (works on active, folded, or evicted turns). Pass event_ids from the context manifest. Release with unpin_context.",
            "parameters": {
                "type": "object",
                "properties": {
                    "turn_ids": {"type": "array", "items": {"type": "string"}, "description": "event_ids of turns to pin"},
                },
                "required": ["turn_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "unpin_context",
            "description": "Remove the pin from one or more turns; they return to normal fold/evict eligibility.",
            "parameters": {
                "type": "object",
                "properties": {
                    "turn_ids": {"type": "array", "items": {"type": "string"}, "description": "event_ids of turns to unpin"},
                },
                "required": ["turn_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recall_turn",
            "description": "Read the full content of one or more turns by event_id for a one-time look, WITHOUT restoring or pinning them - works on active, folded, or evicted turns. The content returns to you transiently and folds away normally; use this to check what a turn said without permanently re-adding it. To KEEP a turn, use pin_context instead.",
            "parameters": {
                "type": "object",
                "properties": {
                    "turn_ids": {"type": "array", "items": {"type": "string"}, "description": "event_ids of turns to read"},
                },
                "required": ["turn_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cleanup_duplicates",
            "description": "Evict every turn flagged as an exact duplicate of an earlier turn (is_duplicate_of in the context manifest). Reversible, never touches pinned or already-evicted turns; the earlier canonical copy of each duplicate stays in context. Reclaims tokens lost to repeated reads or tool results.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "evict_context",
            "description": "Evict one or more turns from the active context to reclaim tokens (reversible). The turn's raw content is preserved; a short stub is shown in its place until restored. Pass event_ids from the context manifest.",
            "parameters": {
                "type": "object",
                "properties": {
                    "turn_ids": {"type": "array", "items": {"type": "string"}, "description": "event_ids of turns to evict"},
                    "stub": {"type": "string", "description": "Optional short marker shown in place of the evicted turn"},
                },
                "required": ["turn_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "restore_context",
            "description": "Restore previously evicted turns back into the active context; the original bytes return verbatim.",
            "parameters": {
                "type": "object",
                "properties": {
                    "turn_ids": {"type": "array", "items": {"type": "string"}, "description": "event_ids of evicted turns to restore"},
                },
                "required": ["turn_ids"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_status",
            "description": "Returns the current training status: whether a run is active, current episode, preset name, and PID.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_context_status",
            "description": "Returns YOUR OWN context budget: used_tokens, breakdown (instructions/conversation/tool_schemas), source (server_exact|estimate), compact_threshold, headroom_to_threshold, over_soft_threshold, n_ctx and pct_of_max/near_hard_limit when the LLM server is up. Cheap and bounded - call it to check budget before/after heavy tools and to decide whether to evict or PROPOSE a compaction to the user.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_live_hyperparameter",
            "description": "Changes a hyperparameter in the currently running trainer without stopping it. Use for learning_rate, epsilon, num_episodes, train_frequency_steps, batch_size.",
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Dot-path of the parameter, e.g. 'learning_rate', 'num_episodes', 'epsilon_end'"},
                    "value":  {"type": "number", "description": "New numeric value to set"},
                },
                "required": ["target", "value"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_training_log",
            "description": "Returns the most recent lines from the training log terminal.",
            "parameters": {
                "type": "object",
                "properties": {
                    "n_lines": {"type": "integer", "description": "Number of recent log lines to return (default 50, max 500)"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_event_log",
            "description": "Returns recent UI event log entries (gallery events, preset loads, run starts/stops).",
            "parameters": {
                "type": "object",
                "properties": {
                    "n_lines": {"type": "integer", "description": "Number of recent events to return (default 30)"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_training_runs",
            "description": "Searches the run database. Returns runs matching the filters. Supports: algorithm (partial), min_score, grid_size, date_after (YYYY-MM-DD), date_before (YYYY-MM-DD), preset_name, sort_by (timestamp_end|max_score), limit.",
            "parameters": {
                "type": "object",
                "properties": {
                    "algorithm":        {"type": "string",  "description": "Filter by algorithm name (e.g. 'dqn', 'ppo')"},
                    "preset_name":      {"type": "string",  "description": "Filter by preset name (partial match)"},
                    "grid_size":        {"type": "string",  "description": "Filter by grid size (e.g. '10x10')"},
                    "min_score":        {"type": "number",  "description": "Minimum max_score to include"},
                    "limit":            {"type": "integer", "description": "Maximum results to return (default 20)"},
                    "sort_by":          {"type": "string",  "description": "Sort field: 'timestamp_end', 'max_score' (default: timestamp_end)"},
                    "date_after":       {"type": "string",  "description": "ISO date YYYY-MM-DD. Only return runs completed on or after this date."},
                    "date_before":      {"type": "string",  "description": "ISO date YYYY-MM-DD. Only return runs completed on or before this date."},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_run_details",
            "description": "Returns full metadata and summary statistics for a specific run.",
            "parameters": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string", "description": "The full run ID string"},
                },
                "required": ["run_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_run_summary",
            "description": "Reads the saved JSON summary file(s) from a run's output folder. Returns interim or final summary data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "run_id":   {"type": "string", "description": "The run ID"},
                    "summary_type": {"type": "string", "description": "'final' or 'latest_interim' (default: final)"},
                },
                "required": ["run_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_training_runs",
            "description": "Side-by-side comparison of two runs. Returns a structured diff of their key metrics.",
            "parameters": {
                "type": "object",
                "properties": {
                    "run_id_a": {"type": "string", "description": "First run ID"},
                    "run_id_b": {"type": "string", "description": "Second run ID"},
                },
                "required": ["run_id_a", "run_id_b"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_run",
            "description": "Requests deletion of a run and its output folder. ALWAYS requires user confirmation — the system will pause and ask the user before any file is deleted.",
            "parameters": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string", "description": "The run ID to delete"},
                    "reason": {"type": "string", "description": "Brief reason for deletion (shown to user in confirmation dialog)"},
                },
                "required": ["run_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_presets",
            "description": "Lists all available preset YAML configs.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_preset",
            "description": "Returns the full YAML contents of a preset as a dict.",
            "parameters": {
                "type": "object",
                "properties": {
                    "preset_name": {"type": "string", "description": "Preset name (filename without .yaml)"},
                },
                "required": ["preset_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_parameters",
            "description": "Returns all dot-path parameter keys for a preset with their current values. Use this before update_parameter to find exact paths.",
            "parameters": {
                "type": "object",
                "properties": {
                    "preset_name": {"type": "string", "description": "Preset name (filename without .yaml)"},
                },
                "required": ["preset_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_parameter",
            "description": "Edits a single parameter in a preset YAML using a dot-path (e.g. 'training.num_episodes'). Always call list_parameters first to verify the path exists.",
            "parameters": {
                "type": "object",
                "properties": {
                    "preset_name": {"type": "string", "description": "Preset name (filename without .yaml)"},
                    "dot_path":    {"type": "string", "description": "Dot-separated key path, e.g. 'agent.hyperparameters.learning_rate'"},
                    "value":       {"description": "New value (string, number, or boolean)"},
                },
                "required": ["preset_name", "dot_path", "value"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_preset",
            "description": "Creates a new preset YAML file from the provided config dict.",
            "parameters": {
                "type": "object",
                "properties": {
                    "preset_name": {"type": "string", "description": "Name for the new preset (no .yaml extension)"},
                    "config":      {"type": "object", "description": "Full RunConfig-compatible dict"},
                },
                "required": ["preset_name", "config"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_preset",
            "description": "Requests deletion of a preset YAML file. ALWAYS requires user confirmation — the system will pause and ask the user before any file is deleted.",
            "parameters": {
                "type": "object",
                "properties": {
                    "preset_name": {"type": "string", "description": "Preset name to delete"},
                    "reason":      {"type": "string", "description": "Brief reason (shown to user in confirmation dialog)"},
                },
                "required": ["preset_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "start_run",
            "description": "Starts a training run using the named preset. Fails if a run is already active.",
            "parameters": {
                "type": "object",
                "properties": {
                    "preset_name": {"type": "string", "description": "Name of the preset to launch"},
                },
                "required": ["preset_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "stop_run",
            "description": "Stops the currently running training. Use mode='graceful' to finish the current episode cleanly, or mode='interrupt' to stop immediately.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mode": {"type": "string", "description": "'graceful' or 'interrupt' (default: graceful)"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_system_prompt",
            "description": "Returns the current active system prompt used for this autopilot session.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_system_prompt",
            "description": "Rewrites the autopilot system prompt. Changes are persisted to workspace/sessions/system_prompt.txt and take effect in the next conversation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "new_prompt": {"type": "string", "description": "The complete new system prompt text"},
                },
                "required": ["new_prompt"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "request_interim_summary",
            "description": "Sends an IPC signal to the currently running trainer to write an interim summary file RIGHT NOW, then waits and returns its contents. Use this when the user asks for a live progress update or when get_run_summary returns no interim files.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "resume_or_finetune_run",
            "description": "Resumes a paused/stopped training run, or starts a new fine-tuning run based on an existing run's checkpoint and configuration.",
            "parameters": {
                "type": "object",
                "properties": {
                    "run_id": {"type": "string", "description": "The ID of the run to resume or fine-tune from."},
                    "mode": {"type": "string", "description": "'resume' (continue same run) or 'finetune' (start new run from its weights)."},
                    "new_run_name": {"type": "string", "description": "Required if mode='finetune'. The name for the new fine-tuning run."},
                },
                "required": ["run_id", "mode"],
            },
        },
    },
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _flatten_dict(d: Any, prefix: str = "") -> Dict[str, Any]:
    """Recursively flatten a nested dict to dot-paths."""
    result = {}
    if isinstance(d, dict):
        for k, v in d.items():
            full_key = f"{prefix}.{k}" if prefix else k
            if isinstance(v, (dict, list)):
                result.update(_flatten_dict(v, full_key))
            else:
                result[full_key] = v
    elif isinstance(d, list):
        for i, v in enumerate(d):
            result.update(_flatten_dict(v, f"{prefix}[{i}]"))
    else:
        result[prefix] = d
    return result


def _set_nested(d: dict, dot_path: str, value: Any) -> None:
    """Set a value in a nested dict using a dot-path, creating missing keys."""
    keys = dot_path.split(".")
    current = d
    for key in keys[:-1]:
        if key not in current or not isinstance(current[key], dict):
            current[key] = {}
        current = current[key]
    current[keys[-1]] = value


def _resolve_preset_path(preset_name: str) -> Optional[Path]:
    """Find a preset YAML file across all known preset directories."""
    rel = preset_name.replace(".", "/")
    for d in PRESETS_DIRS:
        for ext in [".yaml", ".yml"]:
            candidate = d / f"{rel}{ext}"
            if candidate.exists():
                return candidate
    # Fallback to rglob search by basename
    base_name = Path(preset_name).name
    for d in PRESETS_DIRS:
        if not d.exists(): continue
        for ext in [".yaml", ".yml"]:
            matches = list(d.rglob(f"{base_name}{ext}"))
            if matches:
                return matches[0]
    return None


def _find_output_dir(run_id: str) -> Optional[Path]:
    """Attempt to find a run's output directory from standard output roots."""
    roots = [Path("output"), Path("outputs"), Path("workspace/runs")]
    for root in roots:
        if not root.exists():
            continue
        for candidate in root.rglob(run_id):
            if candidate.is_dir():
                return candidate
        # Also try direct child
        direct = root / run_id
        if direct.exists():
            return direct
    return None


# ── Main service class ─────────────────────────────────────────────────────────

class AutopilotManager:
    """
    Owns session state, tool execution, and confirmation gating.
    One instance lives for the lifetime of the server.
    """

    def __init__(self, training_manager_ref: Any):
        self._training_manager = training_manager_ref
        self._session_history: List[Dict[str, Any]] = []
        self._session_name: str = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self._system_prompt: str = self._load_system_prompt()
        self._pending_confirmation: Optional[Dict[str, Any]] = None
        self._last_prompt_tokens: int = 0  # patch007: server-exact prompt_tokens (last turn)
        self._inference_options: Dict[str, Any] = {
            "temperature":    0.6,
            "top_p":          0.95,
            "min_p":          0.0,
            "max_tokens":     4096,
            "enable_thinking": False,
            "thinking_budget": -1,
        }
        # In-memory event log (populated by the training manager websocket bridge)
        self._event_log: List[str] = []
        self._log_buffer: List[str] = []  # rolling buffer of training log lines
        # Guardrails (loaded from ui_config.json if present, else defaults)
        self._guardrails: Dict[str, Any] = self._load_guardrails()
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        # patch021: durable spine session id + resume most-recent on boot
        self._session_id: str = "default"
        self._restore_from_store()

    # ── System prompt ──────────────────────────────────────────────────────────

    def _load_system_prompt(self) -> str:
        if SYSTEM_PROMPT_FILE.exists():
            try:
                return SYSTEM_PROMPT_FILE.read_text(encoding="utf-8")
            except Exception:
                pass
        return DEFAULT_SYSTEM_PROMPT

    def get_system_prompt(self) -> str:
        return self._system_prompt

    def _agent_name(self) -> str:
        try:
            cfg = json.loads(Path("data/user_config/settings.json").read_text(encoding="utf-8"))
            return (cfg.get("agent_name") or "Alice").strip() or "Alice"
        except Exception:
            return "Alice"

    def system_prompt_for_llm(self) -> str:
        # Name read fresh each turn so a UI change applies next message (no prompt-file edit).
        return f"Your name is {self._agent_name()}. You are the user's autopilot, guiding the user through reinforcement learning training.\n\n" + self._system_prompt

    def set_system_prompt(self, new_prompt: str) -> None:
        self._system_prompt = new_prompt
        SYSTEM_PROMPT_FILE.write_text(new_prompt, encoding="utf-8")

    # ── Session management ─────────────────────────────────────────────────────

    def get_history(self) -> List[Dict[str, Any]]:
        return list(self._session_history)

    def get_history_ui(self) -> List[Dict[str, Any]]:
        """Tagged UI timeline (turns + compaction containers w/ seq ranges)."""
        from apps.rldeck.api.services.autopilot.store.store_compaction import history_ui
        return history_ui(self._session_id)

    def load_folded_range(self, from_seq, to_seq) -> List[Dict[str, Any]]:
        """Raw turns a compaction folded (on-demand 'show original')."""
        from apps.rldeck.api.services.autopilot.store.store_compaction import (
            load_folded_range as _lfr)
        return _lfr(self._session_id, from_seq, to_seq)


    EPHEMERAL_TOOLS = {"context_manifest", "get_run_summary", "get_run_details", "compare_training_runs"}

    def _ephemeral_call_ids(self) -> List[str]:
        """tool_call_ids (in order) whose source tool is an EPHEMERAL_TOOL - resolved from
        in-memory history (the name lives on the assistant tool_call, not the result)."""
        names: Dict[str, Any] = {}
        for m in self._session_history:
            if m.get("role") == "assistant":
                for tc in (m.get("tool_calls") or []):
                    names[tc.get("id")] = (tc.get("function") or {}).get("name")
        out: List[str] = []
        for m in self._session_history:
            if m.get("role") == "tool" and names.get(m.get("tool_call_id")) in self.EPHEMERAL_TOOLS:
                out.append(m.get("tool_call_id"))
        return out

    def _sweep_ephemeral_results(self, keep_latest: bool = False) -> int:
        """Evict transient introspection results (0.7). keep_latest leaves the newest live
        (mid-turn); False collapses all (turn-end). Reversible (in_context=2)."""
        cids = self._ephemeral_call_ids()
        if keep_latest and cids:
            cids = cids[:-1]
        if not cids:
            return 0
        from apps.rldeck.api.services.autopilot.store.store_files import live_tool_result_ids, evict_turns
        eids = live_tool_result_ids(self._session_id, cids)
        if not eids:
            return 0
        n = evict_turns(eids, self._session_id, stub="[auto-collapsed: transient introspection result]")
        if n:
            self._refresh_active_context()
        return n

    RESULT_SIZE_CAP_TOKENS = 8000  # 136: a single non-ephemeral tool result over this
    # lingers across turns -> collapse at turn-end (0.7). ~1/3 of the 24000 soft threshold.

    def _sweep_oversized_results(self, cap_tokens: int) -> int:
        """Collapse non-ephemeral tool results larger than cap_tokens at turn-end (0.7).
        The agent already consumed the result on its own turn; this stops it LINGERING.
        Reversible (evict_turns -> in_context=2 + stub); pinned rows are excluded by
        live_tool_result_ids. Ephemeral tools are owned by _sweep_ephemeral_results."""
        from apps.rldeck.api.services.autopilot.context.tokenizer import get_counter
        counter = get_counter("qwen3")
        names: Dict[str, Any] = {}
        for m in self._session_history:
            if m.get("role") == "assistant":
                for tc in (m.get("tool_calls") or []):
                    names[tc.get("id")] = (tc.get("function") or {}).get("name")
        cids: List[str] = []
        for m in self._session_history:
            if m.get("role") != "tool":
                continue
            cid = m.get("tool_call_id")
            if names.get(cid) in self.EPHEMERAL_TOOLS:
                continue
            if counter.count_text(str(m.get("content", ""))) > cap_tokens:
                cids.append(cid)
        if not cids:
            return 0
        from apps.rldeck.api.services.autopilot.store.store_files import live_tool_result_ids, evict_turns
        eids = live_tool_result_ids(self._session_id, cids)
        if not eids:
            return 0
        n = evict_turns(eids, self._session_id,
                        stub="[auto-collapsed: oversized tool result - recall to view]")
        if n:
            self._refresh_active_context()
        return n

    def append_message(self, message: Dict[str, Any]) -> None:
        self._session_history.append(message)
        try:
            save_turns([from_llm_dict(message)], self._session_id)
        except Exception as e:
            logger.warning("[spine] save_turns failed (session=%s): %s", self._session_id, e)
        try:  # 126: ephemeral context hygiene (0.7)
            _role = message.get("role")
            if _role == "assistant" and not message.get("tool_calls"):
                self._sweep_ephemeral_results(keep_latest=False)
                self._sweep_oversized_results(self.RESULT_SIZE_CAP_TOKENS)
            elif _role == "tool":
                self._sweep_ephemeral_results(keep_latest=True)
        except Exception as _e:
            logger.warning("[ephemeral] sweep failed: %s", _e)

    def clear_history(self) -> None:
        self._session_history = []
        self._last_prompt_tokens = 0  # patch007
        # patch021: append-only - old turns stay in the store; fresh session id
        self._session_id = f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    # -- Durable spine sessions (autopilot_store.db) --------------------------
    def _restore_from_store(self) -> None:
        """On boot, resume the most-recent stored session (or 'default')."""
        try:
            sessions = _store_list_sessions()
            self._session_id = sessions[0] if sessions else "default"
            if sessions:
                from apps.rldeck.api.services.autopilot.store.store_compaction import load_active_context as _lac
                self._session_history = convert_to_llm(_lac(self._session_id))
                self._last_prompt_tokens = 0
                logger.info("[spine] resumed session=%s (%d turns)",
                            self._session_id, len(self._session_history))
        except Exception as e:
            logger.warning("[spine] restore skipped: %s", e)
            self._session_id = "default"

    def load_store_session(self, session_id: str) -> List[Dict[str, Any]]:
        """Switch to a stored session and reload its history into memory."""
        self._session_id = session_id
        self._session_history = convert_to_llm(load_turns(session_id))
        self._last_prompt_tokens = 0
        return self._session_history

    def list_store_sessions(self) -> List[str]:
        try:
            return _store_list_sessions()
        except Exception:
            return []

    def current_session_name(self) -> str:
        """The active session id/name (Option-1: name == session_id)."""
        return self._session_id

    def save_current_session_as(self, name: str) -> str:
        """Option 1: name the live spine session (re-key its turns)."""
        name = (name or "").strip() or self._session_id
        if name != self._session_id:
            rename_session(self._session_id, name)
            self._session_id = name
        return name

    def save_session(self, name: Optional[str] = None) -> str:
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        fname = f"{name or self._session_name}.json"
        path = SESSIONS_DIR / fname
        payload = {
            "session_name":   fname,
            "saved_at":       datetime.now().isoformat(),
            "system_prompt":  self._system_prompt,
            "history":        self._session_history,
        }
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return str(path)

    def load_session(self, name: str) -> List[Dict[str, Any]]:
        path = SESSIONS_DIR / (name if name.endswith(".json") else f"{name}.json")
        if not path.exists():
            raise FileNotFoundError(f"Session not found: {path}")
        payload = json.loads(path.read_text(encoding="utf-8"))
        self._session_history = payload.get("history", [])
        self._last_prompt_tokens = 0  # patch007: prior-session count is meaningless
        saved_prompt = payload.get("system_prompt")
        if saved_prompt:
            self._system_prompt = saved_prompt
        return self._session_history

    def list_sessions(self) -> List[Dict[str, Any]]:
        SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        sessions = []
        for f in sorted(SESSIONS_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
            sessions.append({
                "name":     f.stem,
                "filename": f.name,
                "modified": datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
                "size_kb":  round(f.stat().st_size / 1024, 1),
            })
        return sessions

    # ── Inference options ──────────────────────────────────────────────────────

    def get_inference_options(self) -> Dict[str, Any]:
        return dict(self._inference_options)

    def update_inference_options(self, options: Dict[str, Any]) -> None:
        allowed = {"temperature", "top_p", "min_p", "max_tokens", "enable_thinking", "thinking_budget"}
        for k, v in options.items():
            if k in allowed:
                self._inference_options[k] = v

    # ── Tool schemas ───────────────────────────────────────────────────────────

    def get_tool_schemas(self) -> List[Dict[str, Any]]:
        return TOOL_SCHEMAS

    # ── Confirmation gate ──────────────────────────────────────────────────────

    def set_pending_confirmation(self, action: str, detail: Dict[str, Any]) -> None:
        self._pending_confirmation = {
            "action":     action,
            "detail":     detail,
            "created_at": time.time(),
        }

    def get_pending_confirmation(self) -> Optional[Dict[str, Any]]:
        if self._pending_confirmation and time.time() - self._pending_confirmation["created_at"] > 300:
            self._pending_confirmation = None  # 5-minute timeout
        return self._pending_confirmation

    def clear_pending_confirmation(self) -> None:
        self._pending_confirmation = None

    # ── Log buffer (fed by metrics_ws bridge) ─────────────────────────────────

    def feed_log_lines(self, lines: List[str]) -> None:
        self._log_buffer.extend(lines)
        if len(self._log_buffer) > 5000:
            self._log_buffer = self._log_buffer[-5000:]

    def feed_event(self, event: str) -> None:
        self._event_log.append(f"{datetime.now().strftime('%H:%M:%S')} {event}")
        if len(self._event_log) > 500:
            self._event_log = self._event_log[-500:]

    # ── Token estimation ───────────────────────────────────────────────────────

    def estimate_tokens(self) -> Dict[str, int]:
        # patch006: real tokenizer counts (Qwen3 vocab when cached, calibrated
        # len/k otherwise) replacing chars//4. Counts tool_call name+args too
        # (the old estimate ignored them). Never raises -> chars//4 fallback.
        try:
            from apps.rldeck.api.services.autopilot.context.tokenizer import get_counter
            counter   = get_counter("qwen3")
            sys_toks  = counter.count_text(self._system_prompt)
            chat_toks = sum(counter.count_message(m) for m in self._session_history)
        except Exception:
            sys_toks  = len(self._system_prompt) // 4
            chat_toks = sum(len(str(m.get("content", ""))) for m in self._session_history) // 4
        _exact = getattr(self, "_last_prompt_tokens", 0) or 0
        try:
            import json as _json
            from apps.rldeck.api.services.autopilot.context.tokenizer import get_counter
            tool_toks = get_counter("qwen3").count_text(_json.dumps(TOOL_SCHEMAS))
        except Exception:
            tool_toks = 2576  # patch061: qwen3 schema-floor fallback (24 schemas)
        return {
            "system_prompt": sys_toks,
            "conversation":  chat_toks,
            "tools":         tool_toks,
            "estimate_total": sys_toks + chat_toks + tool_toks,
            "server_exact":  _exact or None,
            "total":         _exact or (sys_toks + chat_toks + tool_toks),
            "source":        "server_exact" if _exact else "estimate",
        }

    async def maybe_compact_history(self, connector, options=None, force=False):
        """patch031b: fold the active context when it exceeds the soft
        threshold; returns True if a fold happened (caller refreshes history).
        Soft threshold only - the model hard context size (n_ctx) is not
        surfaced in the autopilot layer yet, so the hard-aware suspend floor
        (compute_suspend_floor) is deferred (ROADMAP s9). Best-effort: a
        summarizer/LLM failure raises out and the caller proceeds unfolded."""
        from apps.rldeck.api.services.autopilot.store.store_compaction import (
            load_active_context, compact_messages,
        )
        from apps.rldeck.api.services.autopilot.context.compaction import estimate_tokens
        from apps.rldeck.api.services.autopilot.codec import convert_to_llm

        opts = options or {}
        threshold = int(opts.get("compact_threshold", 24000))
        keep_recent = int(opts.get("keep_recent_tokens", 20000))
        keep_head = int(opts.get("keep_head_turns", 2))
        hard_floor = int(opts.get("hard_context_floor", 28000))  # 137: empirical VRAM-safe ceiling (OOM ~33k) - well below n_ctx 65536
        if force:
            # compact-now: tighten the keep-recent window so a session
            # just over (or under) the soft threshold still has a
            # foldable middle - otherwise the 20k window swallows it.
            keep_recent = 0  # 085: force folds maximally; find_cut_point keeps >=1 complete turn

        msgs = load_active_context(self._session_id)
        current = getattr(self, "_last_prompt_tokens", 0) or sum(
            estimate_tokens(m) for m in msgs)
        logger.info("[autopilot] compaction check: current=%d threshold=%d exact=%d est=%d force=%s msgs=%d",
                    current, threshold, getattr(self, "_last_prompt_tokens", 0),
                    sum(estimate_tokens(m) for m in msgs), force, len(msgs))
        if not force and current > hard_floor:  # 137: hard guard - escalate to a keep-from-bypassed reclaiming fold
            force = True
            keep_recent = 0
            logger.warning("[autopilot] current=%d over hard floor %d -> forcing reclaiming fold", current, hard_floor)
        if not force and current <= threshold:
            return False

        async def _summarize(text):
            prompt = ("Summarize the following conversation history. Begin "
                      "your response with a single line 'TITLE: ' followed by a "
                      "3-5 word title, then a blank line, then the summary. Focus "
                      "strictly on: 1) the user's original goal 2) decisions "
                      "made 3) current progress 4) important context "
                      "discovered.\n\nCONVERSATION:\n" + text)
            sopts = {"temperature": 0.3, "enable_thinking": False, "max_tokens": 2048}
            acc = []
            async for delta in connector.stream_completion_async(
                    messages=[{"role": "user", "content": prompt}],
                    tools=None, options=sopts):
                piece = delta.get("content")
                if piece:
                    acc.append(piece)
            return "".join(acc) or "[summary unavailable]"

        async def _choose_keep_from(messages, candidate_cut):
            # 087: list the about-to-be-folded turns near the cut; the agent
            # returns the EARLIEST index that must stay live (or NONE).
            # resolve_effective_cut clamps/snaps - the agent can only PROTECT.
            import re as _re
            from apps.rldeck.api.services.autopilot.agent_types import CompactionMessage as _CM
            lo = max(0, candidate_cut - 20)
            lines = []
            for _idx in range(lo, candidate_cut):
                _m = messages[_idx]
                if isinstance(_m, _CM):
                    continue
                _role = getattr(_m, "role", type(_m).__name__)
                _body = (getattr(_m, "content", "") or "")[:300].replace("\n", " ")
                lines.append(f"[{_idx}] {_role}: {_body}")
            kf_prompt = (
                "These conversation turns are about to be folded into a summary "
                "to reclaim context. If any is still load-bearing for the current "
                "task and must stay verbatim, reply with one line 'KEEP-FROM: "
                "<index>' giving the EARLIEST such turn's [index] - everything from "
                "there on stays live. If nothing must be kept, reply 'KEEP-FROM: "
                "NONE'. Reply with ONLY that one line.\n\n" + "\n".join(lines))
            kfopts = {"temperature": 0.0, "enable_thinking": False, "max_tokens": 32}
            _acc = []
            async for _delta in connector.stream_completion_async(
                    messages=[{"role": "user", "content": kf_prompt}],
                    tools=None, options=kfopts):
                _p = _delta.get("content")
                if _p:
                    _acc.append(_p)
            _mt = _re.search(r"KEEP-FROM:\s*(\d+)", "".join(_acc))
            _val = int(_mt.group(1)) if _mt else None
            if _val is not None:
                logger.info("[autopilot] keep-from: agent protects from index %d", _val)
            return _val
        new_msgs = await compact_messages(
            msgs, _summarize, self._session_id,
            keep_recent_tokens=keep_recent, keep_head_turns=keep_head,
            choose_keep_from=(_choose_keep_from if (opts.get("agent_keep_from", True) and not force) else None))
        if len(new_msgs) >= len(msgs):
            return False
        self._session_history = convert_to_llm(load_active_context(self._session_id))
        self._last_prompt_tokens = 0
        logger.info("[autopilot] compacted session %s: %d -> %d msgs",
                    self._session_id, len(msgs), len(new_msgs))
        return True

    def record_prompt_tokens(self, n: Any) -> None:
        """patch007: store the server exact prompt_tokens from the last
        completion usage chunk. estimate_tokens prefers it (it includes the
        chat-template + tool-schema overhead the estimate cannot see). Reset
        on clear_history / load_session."""
        try:
            n = int(n)
            if n > 0:
                self._last_prompt_tokens = n
        except (TypeError, ValueError):
            pass

    # ── Guardrails ─────────────────────────────────────────────────────────────

    _GUARDRAIL_DEFAULTS: Dict[str, Any] = {
        "require_confirmation_for_delete": True,   # delete_run / delete_preset
        "require_confirmation_for_start":  False,  # start_run autonomously
        "require_confirmation_for_stop":   False,  # stop_run autonomously
        "max_tool_rounds":                 10,
        "max_consecutive_runs":            5,
    }

    def _load_guardrails(self) -> Dict[str, Any]:
        g = dict(self._GUARDRAIL_DEFAULTS)
        try:
            cfg_path = Path("data/user_config/ui_config.json")
            if cfg_path.exists():
                cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
                for k in g:
                    if k in cfg.get("autopilot_guardrails", {}):
                        g[k] = cfg["autopilot_guardrails"][k]
        except Exception:
            pass
        return g

    def get_guardrails(self) -> Dict[str, Any]:
        return dict(self._guardrails)

    def set_guardrail(self, key: str, value: Any) -> None:
        if key in self._GUARDRAIL_DEFAULTS:
            self._guardrails[key] = value
            # Persist to ui_config.json
            try:
                cfg_path = Path("data/user_config/ui_config.json")
                cfg = {}
                if cfg_path.exists():
                    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
                cfg.setdefault("autopilot_guardrails", {})[key] = value
                cfg_path.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
            except Exception as e:
                logger.warning("Could not persist guardrail %s: %s", key, e)

    # ════════════════════════════════════════════════════════════════════════════
    # TOOL IMPLEMENTATIONS
    # Every tool_* method corresponds to one entry in TOOL_SCHEMAS.
    # Return value is always a plain dict — the router serializes it to JSON.
    # ════════════════════════════════════════════════════════════════════════════

    async def execute_tool(self, name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Dispatch a tool call by name. Returns a structured result dict."""
        dispatch = {
            "context_manifest":            self._tool_context_manifest,
            "cleanup_duplicates":          self._tool_cleanup_duplicates,
            "evict_context":               self._tool_evict_context,
            "restore_context":             self._tool_restore_context,
            "pin_context":                 self._tool_pin_context,
            "unpin_context":               self._tool_unpin_context,
            "recall_turn":                 self._tool_recall_turn,
            "get_status":                  self._tool_get_status,
            "get_context_status":          self._tool_get_context_status,
            "update_live_hyperparameter":  self._tool_update_live_hyperparameter,
            "get_training_log":            self._tool_get_training_log,
            "get_event_log":               self._tool_get_event_log,
            "find_training_runs":          self._tool_find_training_runs,
            "get_run_details":             self._tool_get_run_details,
            "get_run_summary":             self._tool_get_run_summary,
            "compare_training_runs":       self._tool_compare_training_runs,
            "delete_run":                  self._tool_delete_run,
            "list_presets":                self._tool_list_presets,
            "get_preset":                  self._tool_get_preset,
            "list_parameters":             self._tool_list_parameters,
            "update_parameter":            self._tool_update_parameter,
            "create_preset":               self._tool_create_preset,
            "delete_preset":               self._tool_delete_preset,
            "start_run":                   self._tool_start_run,
            "stop_run":                    self._tool_stop_run,
            "resume_or_finetune_run":      self._tool_resume_or_finetune_run,
            "get_system_prompt":           self._tool_get_system_prompt,
            "update_system_prompt":        self._tool_update_system_prompt,
            "request_interim_summary":     self._tool_request_interim_summary,
        }
        handler = dispatch.get(name)
        if not handler:
            return {"error": f"Unknown tool: {name}"}
        try:
            return await handler(args)
        except Exception as e:
            logger.exception("Tool %s raised an exception", name)
            return {"error": str(e), "tool": name}

    # ── Tool: get_status ──────────────────────────────────────────────────────

    def _refresh_active_context(self) -> None:
        """patch060: rebuild the live in-memory context from the store after a
        context-mutating tool (evict/restore) so the change applies on the NEXT
        LLM round, not next turn, and estimate_tokens/get_context reflect it at
        once. Mirrors maybe_compact_history's post-fold refresh."""
        from apps.rldeck.api.services.autopilot.store.store_compaction import load_active_context
        from apps.rldeck.api.services.autopilot.codec import convert_to_llm
        self._session_history = convert_to_llm(load_active_context(self._session_id))
        self._last_prompt_tokens = 0

    async def _tool_cleanup_duplicates(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_cleanup import context_manifest
        rows = context_manifest(self._session_id)
        dups = [r["event_id"] for r in rows
                if r.get("is_duplicate_of") and r.get("state") == "live" and not r.get("pinned")]
        if not dups:
            return {"evicted": 0, "turn_ids": [], "note": "no live duplicates"}
        return await self._tool_evict_context({"turn_ids": dups, "stub": "[duplicate of an earlier turn]"})

    async def _tool_evict_context(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_files import evict_turns
        turn_ids = args.get("turn_ids") or []
        n = evict_turns(turn_ids, self._session_id, stub=args.get("stub"))
        self._refresh_active_context()
        return {"evicted": n, "turn_ids": turn_ids}

    async def _tool_restore_context(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_files import restore_evicted
        turn_ids = args.get("turn_ids") or []
        n = restore_evicted(turn_ids, self._session_id)
        self._refresh_active_context()
        return {"restored": n, "turn_ids": turn_ids}

    async def _tool_pin_context(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_files import set_pinned
        turn_ids = args.get("turn_ids") or []
        n = set_pinned(turn_ids, self._session_id, pinned=True)
        self._refresh_active_context()
        return {"pinned": n, "turn_ids": turn_ids}

    async def _tool_unpin_context(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_files import set_pinned
        turn_ids = args.get("turn_ids") or []
        n = set_pinned(turn_ids, self._session_id, pinned=False)
        self._refresh_active_context()
        return {"unpinned": n, "turn_ids": turn_ids}

    async def _tool_recall_turn(self, args: Dict[str, Any]) -> Dict[str, Any]:
        # 089: transient peek - read content by id, NO state change (not restored,
        # not pinned). Enters context only as this tool_result; folds away normally.
        from apps.rldeck.api.services.autopilot.store.store_files import read_turns
        turn_ids = args.get("turn_ids") or []
        rows = read_turns(turn_ids, self._session_id)
        return {"recalled": len(rows), "turns": rows}

    def get_context_manifest(self) -> List[Dict[str, Any]]:
        """Public read for GET /api/autopilot/manifest (panel data path)."""
        from apps.rldeck.api.services.autopilot.store.store_cleanup import context_manifest
        return context_manifest(self._session_id)

    def get_summaries(self) -> List[Dict[str, Any]]:
        """Public read for GET /api/autopilot/summaries (Compactions section)."""
        from apps.rldeck.api.services.autopilot.store.store_cleanup import list_summaries
        return list_summaries(self._session_id)

    async def _tool_get_context_status(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """Cheap, bounded read of the agent's own context budget (0.7): used vs n_ctx vs
        the soft compaction threshold, so the agent can evict/compact or propose it."""
        est = self.estimate_tokens()
        used = int(est.get("total", 0))
        threshold = 24000
        try:
            import json as _json
            from pathlib import Path as _P
            root = _P(__file__).resolve()
            sp = None
            for _ in range(8):
                cand = root / "data" / "user_config" / "settings.json"
                if cand.exists():
                    sp = cand
                    break
                root = root.parent
            if sp:
                cfg = _json.loads(sp.read_text(encoding="utf-8"))
                threshold = int((cfg.get("rldeck_ap_inference") or {}).get("compact_threshold", 24000))
        except Exception:
            threshold = 24000
        n_ctx = None
        try:
            from apps.rldeck.api.routers.llm import get_server_props
            props = await get_server_props()
            n_ctx = props.get("n_ctx")
        except Exception:
            n_ctx = None
        out: Dict[str, Any] = {
            "used_tokens": used,
            "source": est.get("source", "estimate"),
            "breakdown": {
                "instructions": int(est.get("system_prompt", 0)),
                "conversation": int(est.get("conversation", 0)),
                "tool_schemas": int(est.get("tools", 0)),
            },
            "compact_threshold": threshold,
            "over_soft_threshold": used >= threshold,
            "headroom_to_threshold": threshold - used,
            "n_ctx": n_ctx,
        }
        if n_ctx:
            out["pct_of_max"] = round(100 * used / int(n_ctx))
            out["headroom_to_max"] = int(n_ctx) - used
            out["near_hard_limit"] = used > 0.9 * float(n_ctx)
        return out

    async def _tool_context_manifest(self, args: Dict[str, Any]) -> Dict[str, Any]:
        from apps.rldeck.api.services.autopilot.store.store_cleanup import context_manifest
        # 124: agent acts only on in-context turns (active/evicted); folded
        # turns are already summarized away. Returning the full folded history
        # dumped ~15k tokens into context on every call (ROADMAP 0.7).
        items = [it for it in context_manifest(self._session_id)
                 if it.get("in_context", 1) != 0]
        return {"items": items, "folded_omitted": True}

    async def _tool_get_status(self, args: Dict[str, Any]) -> Dict[str, Any]:
        status = self._training_manager.get_status()
        return {
            "running":      status["status"] == "running",
            "pid":          status.get("pid"),
            "active_run":   status.get("active_run"),
            "preset_name":  status.get("preset_name"),
        }

    # ── Tool: update_live_hyperparameter ─────────────────────────────────────

    async def _tool_update_live_hyperparameter(self, args: Dict[str, Any]) -> Dict[str, Any]:
        target = str(args.get("target", ""))
        value  = args.get("value")
        if not target or value is None:
            return {"error": "target and value are required"}
        if not self._training_manager.is_running():
            return {"error": "No training run is currently active"}

        # Autopilot Super Senses: Validate live updates too
        schema_path = Path("frontend/src/lib/parameter_schema.json")
        if schema_path.exists():
            try:
                schema_list = json.loads(schema_path.read_text(encoding="utf-8"))
                entry = next((item for item in schema_list if item.get("ipcKey") == target or item["path"].split(".")[-1] == target), None)
                if entry:
                    if entry.get("type") == "number":
                        try:
                            num_val = float(value)
                            value = num_val if entry.get("decimals", 0) > 0 else int(num_val)
                        except ValueError:
                            return {"error": f"Value for {target} must be a number."}
                        if entry.get("min") is not None and value < entry.get("min"):
                            return {"error": f"Value {value} is below the minimum allowed ({entry['min']}) for {target}."}
                        if entry.get("max") is not None and value > entry.get("max"):
                            return {"error": f"Value {value} is above the maximum allowed ({entry['max']}) for {target}."}
            except Exception:
                pass

        self._training_manager.send_ipc_command({"command": "update_live_hyperparameter", "target": target, "value": value})
        return {"ok": True, "target": target, "value": value, "message": f"Sent {target}={value} to trainer"}

    # ── Tool: get_training_log ────────────────────────────────────────────────

    async def _tool_get_training_log(self, args: Dict[str, Any]) -> Dict[str, Any]:
        n = min(int(args.get("n_lines", 50)), 500)
        # Pull any new lines from the training manager queue directly
        # (defensive: in case metrics_ws hasn't fed them yet this cycle)
        try:
            fresh = self._training_manager.get_new_logs()
            if fresh:
                text_lines = []
                for item in fresh:
                    if isinstance(item, dict):
                        text_lines.append(item.get("message", str(item)))
                    else:
                        text_lines.append(str(item))
                self.feed_log_lines(text_lines)
        except Exception:
            pass
        lines = self._log_buffer[-n:] if self._log_buffer else []
        return {
            "lines": lines,
            "total_buffered": len(self._log_buffer),
            "note": "Empty buffer usually means the run just started or has already finished." if not lines else None,
        }

    # ── Tool: get_event_log ───────────────────────────────────────────────────

    async def _tool_get_event_log(self, args: Dict[str, Any]) -> Dict[str, Any]:
        n = min(int(args.get("n_lines", 30)), 200)
        events = self._event_log[-n:]
        return {"events": events, "count": len(events)}

    # ── Tool: find_training_runs ──────────────────────────────────────────────

    async def _tool_find_training_runs(self, args: Dict[str, Any]) -> Dict[str, Any]:
        try:
            from src.utils.metadata_manager import MetadataManager
            from apps.rldeck.api.routers.runs import _enrich_run
            mm = MetadataManager()

            limit       = min(int(args.get("limit", 20)), 100)
            sort_by     = args.get("sort_by", "timestamp_end")
            min_score   = args.get("min_score")
            algo        = args.get("algorithm")
            preset      = args.get("preset_name")
            grid        = args.get("grid_size")
            date_after  = args.get("date_after")   # "YYYY-MM-DD"
            date_before = args.get("date_before")  # "YYYY-MM-DD"

            # Database fetch
            db_sort = sort_by if sort_by in ["timestamp_end", "max_score", "run_id", "preset_name"] else "timestamp_end"
            rows = mm.find_training_runs(
                preset_name=preset,
                min_score=float(min_score) if min_score is not None else None,
                sort_by=db_sort,
            )

            # Enrich from disk -- per-item error handling so one bad run
            # doesn't silently kill the entire result list.
            runs = []
            enrich_errors = []
            for r in rows:
                try:
                    runs.append(_enrich_run(r))
                except Exception as enrich_err:
                    # Keep the raw DB row so it still appears in results
                    raw = dict(r)
                    raw.setdefault("algorithm", "unknown")
                    raw.setdefault("grid_size", "N/A")
                    raw.setdefault("episode_count", 0)
                    raw.setdefault("termination_code", raw.get("termination_reason", "unknown"))
                    runs.append(raw)
                    enrich_errors.append(f"{r.get('run_id', '?')}: {enrich_err}")

            # Post-filter in memory
            if algo:
                runs = [r for r in runs if algo.lower() in r.get("algorithm", "").lower()]
            if grid:
                runs = [r for r in runs if grid.lower() == r.get("grid_size", "").lower()]

            # Date filters against date_completed field ("YYYY-MM-DD" string)
            if date_after:
                runs = [r for r in runs if (r.get("date_completed") or "") >= date_after]
            if date_before:
                runs = [r for r in runs if (r.get("date_completed") or "") <= date_before]

            # Memory sort for non-DB fields
            if sort_by == "algorithm":
                runs.sort(key=lambda x: x.get("algorithm", ""), reverse=True)
            elif sort_by == "grid_size":
                runs.sort(key=lambda x: x.get("grid_size", ""), reverse=True)

            runs = runs[:limit]

            result = {
                "count": len(runs),
                "runs": [
                    {
                        "run_id":           r.get("run_id"),
                        "preset_name":      r.get("preset_name"),
                        "algorithm":        r.get("algorithm"),
                        "grid_size":        r.get("grid_size"),
                        "max_score":        r.get("max_score"),
                        "episode_count":    r.get("episode_count"),
                        "date_completed":   r.get("date_completed"),
                        "termination_code": r.get("termination_code"),
                    }
                    for r in runs
                ],
            }
            if enrich_errors:
                result["enrich_warnings"] = enrich_errors
            return result

        except Exception as e:
            import traceback
            return {"error": str(e), "traceback": traceback.format_exc()}

    # ── Tool: get_run_details ─────────────────────────────────────────────────

    async def _tool_get_run_details(self, args: Dict[str, Any]) -> Dict[str, Any]:
        run_id = args.get("run_id", "")
        if not run_id:
            return {"error": "run_id is required"}
        try:
            from src.utils.metadata_manager import MetadataManager
            mm = MetadataManager()
            run = mm.get_run_details(run_id)
            if not run:
                return {"error": f"Run not found: {run_id}"}
            return {"run": run}
        except Exception as e:
            return {"error": str(e)}

    # ── Tool: get_run_summary ─────────────────────────────────────────────────

    async def _tool_get_run_summary(self, args: Dict[str, Any]) -> Dict[str, Any]:
        run_id       = args.get("run_id", "")
        summary_type = args.get("summary_type", "final")
        if not run_id:
            return {"error": "run_id is required"}

        output_dir = _find_output_dir(run_id)

        if summary_type == "final":
            # Search in correct filename order (rldeck writes summary_final.json)
            candidates = ["summary_final.json", "final_summary.json", "run_summary.json", "summary.json"]
            if output_dir:
                for name in candidates:
                    f = output_dir / name
                    if f.exists():
                        try:
                            return {"summary": json.loads(f.read_text(encoding="utf-8"))}
                        except Exception as e:
                            return {"error": f"Failed to parse {name}: {e}"}

            # Fallback: return DB metadata so the agent still has useful info
            try:
                from src.utils.metadata_manager import MetadataManager
                mm  = MetadataManager()
                row = mm.get_run_details(run_id)
                if row:
                    return {
                        "summary": None,
                        "fallback": "db_metadata",
                        "note": "No summary JSON file found on disk. Returning database metadata instead.",
                        "run_id":            row.get("run_id"),
                        "max_score":         row.get("max_score"),
                        "avg_score_final":   row.get("avg_score_final"),
                        "termination_reason": row.get("termination_reason"),
                        "date_completed":    row.get("date_completed"),
                        "total_env_steps":   row.get("total_env_steps"),
                        "searched": str(output_dir) if output_dir else "output dir not found",
                    }
            except Exception:
                pass
            return {
                "error": "No final summary file found and run not in database.",
                "searched": str(output_dir) if output_dir else "output dir not found",
            }

        else:  # latest_interim
            if not output_dir:
                return {"error": f"Output directory not found for run: {run_id}"}
            # rldeck writes interim summaries as summary_interim_*.json
            interim_files = sorted(output_dir.glob("summary_interim_*.json"))
            if not interim_files:
                interim_files = sorted(output_dir.glob("*interim*summary*.json"))
            if not interim_files:
                interim_files = sorted(output_dir.glob("*interim*.json"))
            if not interim_files:
                return {
                    "error": "No interim summary files found. The run may still be initializing or may not write interim summaries.",
                    "searched": str(output_dir),
                    "tip": "Use get_training_log to see live progress, or request_interim_summary to trigger one now.",
                }
            latest = interim_files[-1]
            try:
                return {
                    "summary":  json.loads(latest.read_text(encoding="utf-8")),
                    "filename": latest.name,
                }
            except Exception as e:
                return {"error": str(e)}

    # ── Tool: compare_training_runs ───────────────────────────────────────────

    async def _tool_compare_training_runs(self, args: Dict[str, Any]) -> Dict[str, Any]:
        run_id_a = args.get("run_id_a", "")
        run_id_b = args.get("run_id_b", "")
        if not run_id_a or not run_id_b:
            return {"error": "run_id_a and run_id_b are both required"}
        try:
            from src.utils.metadata_manager import MetadataManager
            mm   = MetadataManager()
            run_a = mm.get_run_details(run_id_a)
            run_b = mm.get_run_details(run_id_b)
            if not run_a:
                return {"error": f"Run not found: {run_id_a}"}
            if not run_b:
                return {"error": f"Run not found: {run_id_b}"}

            COMPARE_FIELDS = [
                "algorithm", "grid_size", "preset_name",
                "max_score", "avg_score_final", "episode_count",
                "duration_str", "termination_code", "total_env_steps",
            ]

            comparison = {}
            for field in COMPARE_FIELDS:
                val_a = run_a.get(field, "N/A")
                val_b = run_b.get(field, "N/A")
                diff  = None
                if isinstance(val_a, (int, float)) and isinstance(val_b, (int, float)):
                    diff = round(val_b - val_a, 4)
                comparison[field] = {"run_a": val_a, "run_b": val_b, "diff": diff}

            winner = None
            score_a = run_a.get("max_score", 0) or 0
            score_b = run_b.get("max_score", 0) or 0
            if score_a > score_b:
                winner = run_id_a
            elif score_b > score_a:
                winner = run_id_b

            return {
                "run_a":      run_id_a,
                "run_b":      run_id_b,
                "comparison": comparison,
                "winner_by_max_score": winner,
            }
        except Exception as e:
            return {"error": str(e)}

    # ── Tool: delete_run (CONFIRMATION REQUIRED) ──────────────────────────────

    async def _tool_delete_run(self, args: Dict[str, Any]) -> Dict[str, Any]:
        run_id = args.get("run_id", "")
        reason = args.get("reason", "Not specified")
        if not run_id:
            return {"error": "run_id is required"}

        # Guardrail: require_confirmation_for_delete (default ON)
        if self._guardrails.get("require_confirmation_for_delete", True):
            self.set_pending_confirmation(
                action="delete_run",
                detail={"run_id": run_id, "reason": reason},
            )
            return {
                "requires_confirmation": True,
                "action":  "delete_run",
                "run_id":  run_id,
                "reason":  reason,
                "message": "⚠ Deletion requires user confirmation. The UI will prompt the user.",
            }
        # Guardrail OFF — execute directly
        try:
            from src.utils.metadata_manager import MetadataManager
            mm = MetadataManager()
            mm.delete_training_run(run_id)
            output_dir = _find_output_dir(run_id)
            if output_dir and output_dir.exists():
                import shutil
                shutil.rmtree(output_dir)
            return {"ok": True, "deleted": run_id, "message": f"Run {run_id} deleted (guardrail disabled)."}
        except Exception as e:
            return {"error": str(e)}

    # ── Tool: list_presets ────────────────────────────────────────────────────

    async def _tool_list_presets(self, args: Dict[str, Any]) -> Dict[str, Any]:
        presets = []
        seen: set = set()
        for d in PRESETS_DIRS:
            if not d.exists():
                continue
            for f in sorted(d.rglob("*.yaml")):
                if f.stem not in seen and not f.name.startswith("temp_"):
                    seen.add(f.stem)
                    try:
                        rel_name = str(f.relative_to(d).with_suffix("")).replace(os.sep, "/")
                    except ValueError:
                        rel_name = f.stem
                    presets.append({
                        "name":      rel_name,
                        "filename":  f.name,
                        "directory": str(f.parent),
                        "modified":  datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
                    })
        return {"count": len(presets), "presets": presets}

    # ── Tool: get_preset ──────────────────────────────────────────────────────

    async def _tool_get_preset(self, args: Dict[str, Any]) -> Dict[str, Any]:
        name = args.get("preset_name", "")
        if not name:
            return {"error": "preset_name is required"}
        path = _resolve_preset_path(name)
        if not path:
            return {"error": f"Preset not found: {name}"}
        try:
            config = yaml.safe_load(path.read_text(encoding="utf-8"))
            return {"preset_name": name, "path": str(path), "config": config}
        except Exception as e:
            return {"error": str(e)}

    # ── Tool: list_parameters ─────────────────────────────────────────────────

    async def _tool_list_parameters(self, args: Dict[str, Any]) -> Dict[str, Any]:
        name = args.get("preset_name", "")
        if not name:
            return {"error": "preset_name is required"}
        path = _resolve_preset_path(name)
        if not path:
            return {"error": f"Preset not found: {name}"}
        try:
            config     = yaml.safe_load(path.read_text(encoding="utf-8"))
            flat       = _flatten_dict(config)

            # Autopilot Super Senses: Enrich the raw yaml dictionary with constraints and tooltips from the universal schema
            schema_path = Path("frontend/src/lib/parameter_schema.json")
            schema_map = {}
            if schema_path.exists():
                schema_list = json.loads(schema_path.read_text(encoding="utf-8"))
                for item in schema_list:
                    schema_map[item["path"]] = item

            enriched_params = {}
            for k, v in flat.items():
                if k in schema_map:
                    schema_entry = schema_map[k]
                    enriched_params[k] = {
                        "value": v,
                        "type": schema_entry.get("type"),
                        "min": schema_entry.get("min"),
                        "max": schema_entry.get("max"),
                        "options": schema_entry.get("options"),
                        "tooltip": schema_entry.get("tooltip"),
                    }
                else:
                    enriched_params[k] = {"value": v}

            return {
                "preset_name":    name,
                "parameter_count": len(flat),
                "parameters":      enriched_params,
            }
        except Exception as e:
            return {"error": str(e)}

    # ── Tool: update_parameter ────────────────────────────────────────────────

    async def _tool_update_parameter(self, args: Dict[str, Any]) -> Dict[str, Any]:
        name     = args.get("preset_name", "")
        dot_path = args.get("dot_path", "")
        value    = args.get("value")
        if not name or not dot_path or value is None:
            return {"error": "preset_name, dot_path, and value are all required"}

        # Autopilot Super Senses: Validate against JSON constraints before applying
        schema_path = Path("frontend/src/lib/parameter_schema.json")
        if schema_path.exists():
            try:
                schema_list = json.loads(schema_path.read_text(encoding="utf-8"))
                schema_map = {item["path"]: item for item in schema_list}
                if dot_path in schema_map:
                    entry = schema_map[dot_path]
                    if entry.get("type") == "number":
                        try:
                            num_val = float(value)
                            value = num_val if entry.get("decimals", 0) > 0 else int(num_val)
                        except ValueError:
                            return {"error": f"Value for {dot_path} must be a number."}
                        if entry.get("min") is not None and value < entry.get("min"):
                            return {"error": f"Value {value} is below the minimum allowed ({entry['min']}) for {dot_path}."}
                        if entry.get("max") is not None and value > entry.get("max"):
                            return {"error": f"Value {value} is above the maximum allowed ({entry['max']}) for {dot_path}."}
                    elif entry.get("type") == "boolean":
                        if isinstance(value, str):
                            value = value.lower() == "true"
                        else:
                            value = bool(value)
                    elif entry.get("type") == "select" and "options" in entry:
                        if str(value) not in entry["options"]:
                            return {"error": f"Value '{value}' is not valid for {dot_path}. Allowed options: {entry['options']}"}
            except Exception:
                pass

        path = _resolve_preset_path(name)
        if not path:
            return {"error": f"Preset not found: {name}"}

        try:
            config = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            old_flat = _flatten_dict(config)
            if dot_path not in old_flat:
                return {
                    "error": f"Path '{dot_path}' not found in preset. Call list_parameters to see available paths.",
                    "available_paths_sample": list(old_flat.keys())[:20],
                }
            old_value = old_flat[dot_path]
            _set_nested(config, dot_path, value)
            with open(path, "w", encoding="utf-8") as f:
                yaml.dump(config, f, sort_keys=False, allow_unicode=True)
            return {
                "ok":         True,
                "preset_name": name,
                "dot_path":   dot_path,
                "old_value":  old_value,
                "new_value":  value,
            }
        except Exception as e:
            return {"error": str(e)}

    # ── Tool: create_preset ───────────────────────────────────────────────────

    async def _tool_create_preset(self, args: Dict[str, Any]) -> Dict[str, Any]:
        name   = args.get("preset_name", "")
        config = args.get("config", {})
        if not name:
            return {"error": "preset_name is required"}
        if not isinstance(config, dict):
            return {"error": "config must be a dict (RunConfig-compatible)"}

        # Default write location
        safe_name = "".join(c for c in name if c.isalnum() or c in "-_/").strip()
        if not safe_name:
            return {"error": "Invalid preset name"}
        path = PRESETS_DIRS[0] / f"{safe_name}.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)

        if path.exists():
            return {"error": f"Preset already exists: {safe_name}.yaml — use update_parameter to modify it"}

        try:
            with open(path, "w", encoding="utf-8") as f:
                yaml.dump(config, f, sort_keys=False, allow_unicode=True)
            return {"ok": True, "preset_name": safe_name, "path": str(path)}
        except Exception as e:
            return {"error": str(e)}

    # ── Tool: delete_preset (CONFIRMATION REQUIRED) ───────────────────────────

    async def _tool_delete_preset(self, args: Dict[str, Any]) -> Dict[str, Any]:
        name   = args.get("preset_name", "")
        reason = args.get("reason", "Not specified")
        if not name:
            return {"error": "preset_name is required"}

        path = _resolve_preset_path(name)
        if not path:
            return {"error": f"Preset not found: {name}"}

        self.set_pending_confirmation(
            action="delete_preset",
            detail={"preset_name": name, "path": str(path), "reason": reason},
        )
        return {
            "requires_confirmation": True,
            "action":      "delete_preset",
            "preset_name": name,
            "path":        str(path),
            "reason":      reason,
            "message":     "⚠ Deletion requires user confirmation. The UI will prompt the user.",
        }

    # ── Tool: start_run ───────────────────────────────────────────────────────

    async def _tool_start_run(self, args: Dict[str, Any]) -> Dict[str, Any]:
        preset_name = args.get("preset_name", "")
        if not preset_name:
            return {"error": "preset_name is required"}
        if self._training_manager.is_running():
            return {"error": "A training run is already active. Stop it first."}

        preset_path = _resolve_preset_path(preset_name)
        if not preset_path:
            return {"error": f"Preset not found: {preset_name}"}

        try:
            from src.config.schema import RunConfig
            config_dict = yaml.safe_load(preset_path.read_text(encoding="utf-8"))
            run_config  = RunConfig(**config_dict)
            self._training_manager.start_run(run_config, preset_name=preset_name)
            return {"ok": True, "preset_name": preset_name, "message": f"Training started with preset '{preset_name}'"}
        except Exception as e:
            return {"error": str(e)}

    # ── Tool: stop_run ────────────────────────────────────────────────────────

    async def _tool_stop_run(self, args: Dict[str, Any]) -> Dict[str, Any]:
        mode = args.get("mode", "graceful")
        if not self._training_manager.is_running():
            return {"error": "No training run is currently active"}

        if mode == "interrupt":
            self._training_manager.stop_run()
            return {"ok": True, "mode": "interrupt", "message": "Training interrupted immediately"}
        else:
            # Graceful: send IPC signal to finish current episode cleanly
            self._training_manager.send_ipc_command({"command": "request_stop_graceful"})
            return {"ok": True, "mode": "graceful", "message": "Graceful stop requested — will finish current episode"}

    # -- Tool: resume_or_finetune_run -----------------------------------------

    async def _tool_resume_or_finetune_run(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """
        Resumes a stopped run from its latest checkpoint, or starts a new
        fine-tuning run based on an existing run's weights and config.

        mode="resume"   -> continues the exact same run (same run_id folder).
        mode="finetune" -> launches a new run using the checkpoint as starting
                          weights; new_run_name becomes the run_name_prefix.
        """
        import json as _json

        run_id       = args.get("run_id", "")
        mode         = args.get("mode", "finetune")
        new_run_name = args.get("new_run_name", f"ft_{run_id[-8:]}")

        if not run_id:
            return {"error": "run_id is required"}

        if self._training_manager.is_running():
            return {"error": "A training run is already active. Stop it first with stop_run."}

        # Locate the run output directory
        from src.utils.metadata_manager import MetadataManager
        mm  = MetadataManager()
        row = mm.get_run_details(run_id)
        if not row:
            return {"error": f"Run not found in database: {run_id}"}

        output_path = Path(row.get("output_path", ""))
        if not output_path.exists():
            return {"error": f"Output directory does not exist: {output_path}"}

        # Find latest checkpoint
        chkpt_dir = output_path / "checkpoints"
        checkpoint_path: Optional[str] = None
        if chkpt_dir.exists():
            dirs = [d for d in chkpt_dir.iterdir() if d.is_dir()]
            if dirs:
                checkpoint_path = str(max(dirs, key=lambda d: d.stat().st_mtime))

        # Load resolved config
        cfg_path = output_path / "run_config_resolved.json"
        if not cfg_path.exists():
            return {"error": f"run_config_resolved.json not found in {output_path}"}

        try:
            config = _json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception as e:
            return {"error": f"Failed to read run config: {e}"}

        # Sanity check -- old configs may be missing agent.algorithm
        if "algorithm" not in config.get("agent", {}):
            return {
                "error": (
                    "The saved run_config_resolved.json is missing agent.algorithm. "
                    "This run was saved by an older version of rldeck and cannot be "
                    "resumed automatically. Launch a new run from the preset instead."
                )
            }

        # Patch metadata
        config.setdefault("metadata", {})
        if mode == "resume":
            config["metadata"]["continuation_mode"] = "resume"
            config["metadata"]["user_description"]  = f"Resume of {run_id}"
        else:
            config["metadata"]["continuation_mode"] = "finetune"
            config["metadata"]["run_name_prefix"]   = new_run_name
            config["metadata"]["user_description"]  = f"Fine-tune from {run_id}"
            config["metadata"]["parent_run_id"]     = run_id
            config["metadata"].pop("run_id", None)

        if checkpoint_path:
            config["_resume_checkpoint_path"] = checkpoint_path

        # Build RunConfig and start
        try:
            from src.config.schema import RunConfig
            run_config = RunConfig(**config)
            self._training_manager.start_run(
                run_config,
                preset_name=new_run_name if mode == "finetune" else run_id,
                checkpoint_path=checkpoint_path,
            )
            return {
                "ok":              True,
                "mode":            mode,
                "parent_run_id":   run_id,
                "checkpoint_used": checkpoint_path,
                "new_run_name":    new_run_name if mode == "finetune" else run_id,
                "message": (
                    f"Fine-tune '{new_run_name}' started from checkpoint of {run_id}."
                    if mode == "finetune"
                    else f"Resumed run {run_id} from checkpoint."
                ),
            }
        except Exception as e:
            return {"error": f"Failed to start run: {e}"}

    # -- Tool: request_interim_summary ----------------------------------------

    async def _tool_request_interim_summary(self, args: Dict[str, Any]) -> Dict[str, Any]:
        """
        Sends an IPC command to the currently running trainer to write an
        interim summary file right now, then waits up to 8 seconds for it
        to appear on disk and returns its contents.
        """
        import asyncio

        if not self._training_manager.is_running():
            return {"error": "No training run is currently active."}

        # Ask trainer to flush an interim summary immediately
        self._training_manager.send_ipc_command({"command": "request_interim_summary"})

        # Determine where to look
        status = self._training_manager.get_status()
        run_name = status.get("active_run")
        if not run_name:
            return {"error": "Run is active but run name not yet resolved. Try again in a few seconds."}

        # Scan output roots for the run folder
        output_dir: Optional[Path] = None
        for root in [Path("output"), Path("outputs"), Path("workspace/runs")]:
            if not root.exists():
                continue
            for candidate in root.rglob(run_name):
                if candidate.is_dir():
                    output_dir = candidate
                    break
            if output_dir:
                break

        if not output_dir:
            return {
                "ok": True,
                "note": "IPC command sent but could not locate run folder to read result. Check back with get_run_summary.",
                "run_name": run_name,
            }

        # Poll for new interim file (up to 8 seconds)
        deadline = 8
        poll_interval = 0.5
        before = set(output_dir.glob("summary_interim_*.json"))
        elapsed = 0.0
        while elapsed < deadline:
            await asyncio.sleep(poll_interval)
            elapsed += poll_interval
            after = set(output_dir.glob("summary_interim_*.json"))
            new_files = after - before
            if new_files:
                newest = max(new_files, key=lambda f: f.stat().st_mtime)
                try:
                    return {
                        "ok": True,
                        "filename": newest.name,
                        "summary": json.loads(newest.read_text(encoding="utf-8")),
                    }
                except Exception as e:
                    return {"error": f"Summary file appeared but could not be read: {e}"}

        return {
            "ok": True,
            "note": "IPC command sent but no new interim file appeared within 8 seconds. "
                    "The trainer may not support this command yet, or the episode interval hasn't been reached.",
            "run_name": run_name,
        }

    # ── Tool: get_system_prompt ───────────────────────────────────────────────

    async def _tool_get_system_prompt(self, args: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "system_prompt": self._system_prompt,
            "char_count":    len(self._system_prompt),
            "token_estimate": len(self._system_prompt) // 4,
            "source": str(SYSTEM_PROMPT_FILE) if SYSTEM_PROMPT_FILE.exists() else "default",
        }

    # ── Tool: update_system_prompt ────────────────────────────────────────────

    async def _tool_update_system_prompt(self, args: Dict[str, Any]) -> Dict[str, Any]:
        new_prompt = args.get("new_prompt", "")
        if not new_prompt or len(new_prompt.strip()) < 20:
            return {"error": "new_prompt must be at least 20 characters"}
        old_len = len(self._system_prompt)
        self.set_system_prompt(new_prompt)
        return {
            "ok":          True,
            "old_length":  old_len,
            "new_length":  len(new_prompt),
            "message":     f"System prompt updated and saved to {SYSTEM_PROMPT_FILE}",
        }

    # ── Confirmation execution (called by router after user confirms) ──────────

    async def execute_confirmed_action(self, action: str, confirmed: bool) -> Dict[str, Any]:
        """
        Called when the user responds to a confirmation dialog.
        confirmed=True executes the destructive action.
        confirmed=False cancels and returns a message for the LLM.
        """
        pending = self._pending_confirmation
        self.clear_pending_confirmation()

        if not pending or pending["action"] != action:
            return {"error": "No matching pending confirmation found"}

        if not confirmed:
            return {
                "cancelled": True,
                "action":    action,
                "message":   "User declined — do not retry this action.",
            }

        # Execute the actual destructive operation
        detail = pending["detail"]

        if action == "delete_run":
            run_id = detail.get("run_id", "")
            try:
                from src.utils.metadata_manager import MetadataManager
                mm = MetadataManager()
                mm.delete_training_run(run_id)
                # Also attempt to remove output folder
                output_dir = _find_output_dir(run_id)
                if output_dir and output_dir.exists():
                    import shutil
                    shutil.rmtree(output_dir)
                return {"ok": True, "deleted": run_id, "message": f"Run {run_id} deleted successfully"}
            except Exception as e:
                return {"error": str(e)}

        elif action == "delete_preset":
            preset_name = detail.get("preset_name", "")
            path_str    = detail.get("path", "")
            try:
                path = Path(path_str)
                if path.exists():
                    path.unlink()
                return {"ok": True, "deleted": preset_name, "message": f"Preset '{preset_name}' deleted successfully"}
            except Exception as e:
                return {"error": str(e)}

        return {"error": f"Unknown action: {action}"}


# ── Singleton instance created by the router on import ─────────────────────────
# The router imports this module and calls autopilot_manager = AutopilotManager(training_manager)
# after the training_manager singleton is available.
