# apps/rldeck/api/routers/autopilot.py
#
# SSE streaming router for the Autopilot feature.
#
# Endpoints:
#   POST /api/autopilot/chat          → SSE stream (main agentic loop)
#   POST /api/autopilot/confirm       → resolve a pending confirmation gate
#   GET  /api/autopilot/session       → list saved sessions
#   POST /api/autopilot/session/save  → save current session
#   POST /api/autopilot/session/load  → load a session
#   DELETE /api/autopilot/session     → clear current session history
#   GET  /api/autopilot/context       → token count + system prompt preview
#   GET  /api/autopilot/system_prompt → get current system prompt
#   POST /api/autopilot/system_prompt → update system prompt
#   GET  /api/autopilot/inference     → get inference options
#   POST /api/autopilot/inference     → update inference options
#
# SSE event types emitted by /chat:
#   token        {"content": "..."}
#   tool_start   {"id": "...", "name": "...", "args": {...}, "summary": "..."}
#   tool_result  {"id": "...", "name": "...", "result": {...}, "duration_ms": N}
#   tool_confirm {"id": "...", "name": "...", "action": "...", "detail": {...}}
#   done         {}
#   error        {"message": "..."}

import asyncio
import json
import logging
import time
import uuid
from typing import Any, AsyncIterator, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/autopilot", tags=["Autopilot"])

# ── Lazy singleton — initialized in main.py after training_manager is available
_manager = None

def get_manager():
    global _manager
    if _manager is None:
        raise RuntimeError("AutopilotManager not initialized. Call init_autopilot_manager() in main.py")
    return _manager

def init_autopilot_manager(training_manager_ref: Any) -> None:
    global _manager
    from apps.rldeck.api.services.autopilot_manager import AutopilotManager
    _manager = AutopilotManager(training_manager_ref)
    logger.info("AutopilotManager initialized")


# ── Request models ─────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message:          str
    inference_options: Optional[Dict[str, Any]] = None

class ConfirmRequest(BaseModel):
    action:    str
    confirmed: bool

class SaveSessionRequest(BaseModel):
    name: Optional[str] = None

class LoadSessionRequest(BaseModel):
    name: str

class SystemPromptRequest(BaseModel):
    new_prompt: str

class InferenceOptionsRequest(BaseModel):
    options: Dict[str, Any]


# ── Tool call summary builder ──────────────────────────────────────────────────
# Produces a one-line human-readable summary for the collapsed tool frame header.

def _tool_summary(name: str, args: Dict[str, Any]) -> str:
    """Build a compact one-line summary for a tool call."""
    try:
        if name == "update_live_hyperparameter":
            return f"{args.get('target')} → {args.get('value')}"
        elif name == "update_parameter":
            return f"{args.get('preset_name')} · {args.get('dot_path')} → {args.get('value')}"
        elif name == "get_run_details":
            return f"run: {str(args.get('run_id', ''))[-8:]}"
        elif name == "get_run_summary":
            return f"run: {str(args.get('run_id', ''))[-8:]} ({args.get('summary_type', 'final')})"
        elif name == "compare_training_runs":
            a = str(args.get('run_id_a', ''))[-6:]
            b = str(args.get('run_id_b', ''))[-6:]
            return f"{a} vs {b}"
        elif name == "find_training_runs":
            parts = []
            for k in ("algorithm", "preset_name", "grid_size", "min_score"):
                if args.get(k):
                    parts.append(f"{k}={args[k]}")
            return ", ".join(parts) if parts else "all runs"
        elif name == "delete_run":
            return f"⚠ {str(args.get('run_id', ''))[-8:]}"
        elif name == "delete_preset":
            return f"⚠ {args.get('preset_name', '')}"
        elif name == "get_preset" or name == "list_parameters":
            return args.get("preset_name", "")
        elif name == "start_run":
            return args.get("preset_name", "")
        elif name == "stop_run":
            return args.get("mode", "graceful")
        elif name == "get_training_log":
            return f"last {args.get('n_lines', 50)} lines"
        elif name == "update_system_prompt":
            chars = len(args.get("new_prompt", ""))
            return f"{chars} chars"
        else:
            # Fallback: first arg value
            first_val = next(iter(args.values()), "") if args else ""
            return str(first_val)[:40]
    except Exception:
        return ""


# ── Tool call fragment accumulator ─────────────────────────────────────────────

class _ToolCallAccumulator:
    """
    Accumulates fragmented tool call deltas from the OpenAI SSE stream.

    The llama.cpp server streams tool call arguments as JSON string fragments
    across multiple delta events. This class buffers them by tool call index
    and reassembles complete tool calls when the stream ends.
    """

    def __init__(self):
        self._calls: Dict[int, Dict[str, Any]] = {}

    def feed(self, tool_calls_delta: List[Dict[str, Any]]) -> None:
        for chunk in tool_calls_delta:
            idx = chunk.get("index", 0)
            if idx not in self._calls:
                self._calls[idx] = {
                    "id":       chunk.get("id", f"call_{idx}"),
                    "type":     "function",
                    "function": {"name": "", "arguments": ""},
                }
            fc = self._calls[idx]["function"]
            fn = chunk.get("function", {})
            if fn.get("name"):
                fc["name"] += fn["name"]
            if fn.get("arguments"):
                fc["arguments"] += fn["arguments"]

    def get_complete_calls(self) -> List[Dict[str, Any]]:
        """Return all accumulated tool calls, parsed and ready to execute."""
        result = []
        for idx in sorted(self._calls.keys()):
            call = self._calls[idx]
            name = call["function"]["name"]
            raw_args = call["function"]["arguments"]
            try:
                args = json.loads(raw_args) if raw_args.strip() else {}
            except json.JSONDecodeError:
                args = {"_raw": raw_args}
            result.append({
                "id":   call["id"],
                "name": name,
                "args": args,
            })
        return result

    def has_calls(self) -> bool:
        return bool(self._calls)

    def reset(self) -> None:
        self._calls = {}


# ── SSE helper ─────────────────────────────────────────────────────────────────

def _sse(event: str, data: Any) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


# ── Main agentic loop ──────────────────────────────────────────────────────────

def _build_connector(llm_endpoint: str):
    """Single LLM-connector construction path - shared by the agent loop
    and the /compact endpoint (one build algorithm, not two)."""
    from src.services.llm.adapters.llama_cpp_adapter import LlamaCppAdapter
    from src.services.llm.llm_connector import LLMConnector
    return LLMConnector(adapter=LlamaCppAdapter(server_url=llm_endpoint))


async def _run_agent_loop(
    manager,
    user_message: str,
    inference_options: Optional[Dict[str, Any]],
) -> AsyncIterator[str]:
    """
    Core agentic loop:
      1. Add user message to history
      2. Stream LLM response, accumulating text + tool call fragments
      3. When stream ends, if tool calls were made:
         a. Emit tool_start event
         b. Execute tool (or gate through confirmation)
         c. Emit tool_result / tool_confirm event
         d. Append tool_result to history
         e. Loop back to step 2
      4. When no more tool calls, emit done
    """
    from src.services.llm.adapters.llama_cpp_adapter import LlamaCppAdapter
    from src.services.llm.llm_connector import LLMConnector, LLMError

    # Merge per-request inference options with manager defaults
    opts = {**manager.get_inference_options()}
    if inference_options:
        opts.update(inference_options)

    # Build the LLM connector using the active server endpoint
    # We read the endpoint from settings storage
    try:
        settings_raw = None
        settings_path = "workspace/sessions/.ui_settings.json"
        import os
        if os.path.exists(settings_path):
            with open(settings_path) as f:
                settings_raw = json.load(f)
    except Exception:
        settings_raw = None

    llm_endpoint = (settings_raw or {}).get("llm_endpoint", "http://127.0.0.1:8080")
    connector = _build_connector(llm_endpoint)

    # Add user message
    manager.append_message({"role": "user", "content": user_message})
    history = manager.get_history()

    max_tool_rounds = 10  # prevent infinite loops
    round_count     = 0

    while round_count < max_tool_rounds:
        round_count += 1
        # patch031b: pre-call context compaction (fold long sessions)
        try:
            if await manager.maybe_compact_history(connector, opts):
                history = manager.get_history()
                yield _sse("system", {"content": "Context compacted - older turns summarized to free space."})
        except Exception as _ce:
            import logging
            logging.getLogger("autopilot").warning("compaction skipped: %s", _ce)
        accumulator   = _ToolCallAccumulator()
        text_buffer   = ""
        finish_reason = "stop"

        messages = [
            {"role": "system", "content": manager.system_prompt_for_llm()},
            *history,
        ]

        try:
            stream = connector.stream_completion_async(
                messages=messages,
                tools=manager.get_tool_schemas(),
                options=opts,
            )

            in_thinking_block = False

            async for delta in stream:
                token_content = ""

                # Reasoning token (from models that stream reasoning_content)
                if delta.get("reasoning_content") is not None:
                    if not in_thinking_block:
                        token_content += "<think>\n"
                        in_thinking_block = True
                    token_content += delta["reasoning_content"]

                # Normal Text token
                if delta.get("content") is not None:
                    if in_thinking_block:
                        token_content += "\n</think>\n\n"
                        in_thinking_block = False
                    token_content += delta["content"]

                if token_content:
                    text_buffer += token_content
                    yield _sse("token", {"content": token_content})

                # Tool call fragment
                if delta.get("tool_calls"):
                    accumulator.feed(delta["tool_calls"])

                # Finish reason
                if delta.get("finish_reason"):
                    finish_reason = delta["finish_reason"]

                # patch007: server-exact prompt token count (trailing usage chunk)
                if delta.get("usage"):
                    try:
                        manager.record_prompt_tokens(delta["usage"].get("prompt_tokens"))
                    except Exception:
                        pass

            # Safely close the think block if stream terminates early
            if in_thinking_block:
                close_tag = "\n</think>\n\n"
                text_buffer += close_tag
                yield _sse("token", {"content": close_tag})

        except LLMError as e:
            yield _sse("error", {"message": str(e)})
            return

        # Append assistant message to history
        assistant_msg: Dict[str, Any] = {"role": "assistant", "content": text_buffer}
        if accumulator.has_calls():
            # Include tool_calls in assistant message for history fidelity
            assistant_msg["tool_calls"] = [
                {
                    "id":       c["id"],
                    "type":     "function",
                    "function": {"name": c["name"], "arguments": json.dumps(c["args"])},
                }
                for c in accumulator.get_complete_calls()
            ]
        manager.append_message(assistant_msg)
        history = manager.get_history()

        # ── No tool calls: we're done ──────────────────────────────────────────
        if not accumulator.has_calls():
            break

        # ── Execute tool calls ─────────────────────────────────────────────────
        for call in accumulator.get_complete_calls():
            call_id   = call["id"]
            tool_name = call["name"]
            tool_args = call["args"]
            summary   = _tool_summary(tool_name, tool_args)

            yield _sse("tool_start", {
                "id":      call_id,
                "name":    tool_name,
                "args":    tool_args,
                "summary": summary,
            })

            t0     = time.monotonic()
            result = await manager.execute_tool(tool_name, tool_args)
            dur_ms = round((time.monotonic() - t0) * 1000)

            # Check if this is a confirmation gate
            if result.get("requires_confirmation"):
                yield _sse("tool_confirm", {
                    "id":     call_id,
                    "name":   tool_name,
                    "action": result["action"],
                    "detail": result,
                })
                # Don't add a tool_result yet — the /confirm endpoint will
                # inject the result after user decision. Stop the loop here
                # until the user responds (they must send a new /chat message
                # or hit /confirm, which re-triggers the loop).
                # For now we append a placeholder so the LLM history stays consistent.
                tool_result_content = json.dumps({
                    "status":  "awaiting_user_confirmation",
                    "action":  result["action"],
                    "message": result["message"],
                })
            else:
                yield _sse("tool_result", {
                    "id":          call_id,
                    "name":        tool_name,
                    "result":      result,
                    "summary":     summary,
                    "duration_ms": dur_ms,
                })
                tool_result_content = json.dumps(result, ensure_ascii=False)

            # Append tool result to history (OpenAI tool message format)
            tool_msg = {
                "role":         "tool",
                "tool_call_id": call_id,
                "name":         tool_name,
                "content":      tool_result_content,
            }
            manager.append_message(tool_msg)
            history = manager.get_history()

            # If confirmation required, pause the loop — we'll resume when
            # the user confirms or cancels via POST /confirm
            if result.get("requires_confirmation"):
                yield _sse("done", {})
                return

    # Loop ended (either no more tool calls or max_tool_rounds reached)
    if round_count >= max_tool_rounds:
        yield _sse("error", {"message": f"Agent loop exceeded {max_tool_rounds} tool rounds — stopping to prevent runaway."})
    else:
        yield _sse("done", {})


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.post("/chat")
async def chat(req: ChatRequest):
    """
    Main agentic endpoint. Returns an SSE stream.
    The client uses EventSource or a custom fetch reader.
    """
    manager = get_manager()

    if not req.message.strip():
        raise HTTPException(status_code=400, detail="message cannot be empty")

    async def event_stream():
        try:
            async for chunk in _run_agent_loop(manager, req.message, req.inference_options):
                yield chunk
        except asyncio.CancelledError:
            logger.info("Autopilot SSE stream cancelled by client")
        except Exception as e:
            logger.exception("Unhandled error in autopilot stream")
            yield _sse("error", {"message": f"Internal error: {e}"})

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control":               "no-cache",
            "X-Accel-Buffering":           "no",
            "Access-Control-Allow-Origin": "*",
        },
    )


@router.post("/confirm")
async def confirm_action(req: ConfirmRequest):
    """
    Resolve a pending confirmation gate.
    After the user confirms or cancels, this injects the result into history
    and the frontend should send a follow-up /chat to continue the agent loop.
    """
    manager = get_manager()
    result  = await manager.execute_confirmed_action(req.action, req.confirmed)

    # Inject result into history so the LLM sees what happened
    tool_msg = {
        "role":    "tool",
        "name":    req.action,
        "content": json.dumps(result, ensure_ascii=False),
    }
    manager.append_message(tool_msg)

    return {"ok": True, "result": result}


@router.get("/session")
async def list_sessions():
    mgr = get_manager()
    return {"sessions": [{"name": s, "modified": ""} for s in mgr.list_store_sessions()],
            "current": mgr.current_session_name()}


@router.post("/session/save")
async def save_session(req: SaveSessionRequest):
    path = get_manager().save_current_session_as(req.name)
    return {"ok": True, "path": path}


@router.post("/session/load")
async def load_session(req: LoadSessionRequest):
    history = get_manager().load_store_session(req.name)
    return {"ok": True, "message_count": len(history)}


@router.delete("/session")
async def clear_session():
    get_manager().clear_history()
    return {"ok": True}


@router.get("/history")
async def get_chat_history():
    """Full conversation history (durable spine) for restore-on-refresh."""
    return {"history": get_manager().get_history()}


@router.get("/context")
async def get_context():
    manager = get_manager()
    return {
        "tokens":         manager.estimate_tokens(),
        "message_count":  len(manager.get_history()),
        "tool_count":     len(manager.get_tool_schemas()),
        "system_prompt_preview": manager.get_system_prompt()[:200] + "…",
        "sessions":       manager.list_sessions()[:5],
    }


class TurnIdsRequest(BaseModel):
    turn_ids: List[str]


@router.post("/pin")
async def pin_turns(req: TurnIdsRequest):
    """Pin turns (survive fold+evict) through the one gate - panel pin button."""
    return await get_manager().execute_tool("pin_context", {"turn_ids": req.turn_ids})


@router.post("/unpin")
async def unpin_turns(req: TurnIdsRequest):
    """Remove pins through the one gate."""
    return await get_manager().execute_tool("unpin_context", {"turn_ids": req.turn_ids})


@router.post("/restore")
async def restore_turns(req: TurnIdsRequest):
    """Un-evict turns (no pin) through the one gate - panel restore button."""
    return await get_manager().execute_tool("restore_context", {"turn_ids": req.turn_ids})


@router.post("/cleanup_dupes")
async def cleanup_dupes():
    """Evict flagged duplicate turns (reversible) through the one gate - panel dup-cleanup button."""
    return await get_manager().execute_tool("cleanup_duplicates", {})


@router.post("/evict")
async def evict_turns(req: TurnIdsRequest):
    """Evict turns from active context (reversible, pinned-safe) through the one gate - kebab evict."""
    return await get_manager().execute_tool("evict_context", {"turn_ids": req.turn_ids})


@router.get("/manifest")
async def get_manifest():
    """Per-turn context manifest (state/dedup/pin) - the ONE data path the
    Context Management panel reads. Reuses store_cleanup.context_manifest."""
    return {"items": get_manager().get_context_manifest()}


@router.post("/compact")
async def compact_now():
    """Force a compaction fold NOW (autopilot-header 'compact now' button).
    Reuses maybe_compact_history - NOT a second fold path."""
    import os
    manager = get_manager()
    settings_raw = None
    try:
        settings_path = "workspace/sessions/.ui_settings.json"
        if os.path.exists(settings_path):
            with open(settings_path) as f:
                settings_raw = json.load(f)
    except Exception:
        settings_raw = None
    llm_endpoint = (settings_raw or {}).get("llm_endpoint", "http://127.0.0.1:8080")
    connector = _build_connector(llm_endpoint)
    compacted = await manager.maybe_compact_history(connector, None, force=True)
    return {"ok": True, "compacted": bool(compacted)}


@router.get("/history_ui")
async def get_history_ui():
    """Tagged UI timeline: turns + compaction containers (kind + seq range).
    The chat renders compaction items as collapsible summary containers."""
    return {"items": get_manager().get_history_ui()}


@router.get("/folded_range")
async def get_folded_range(from_seq: int | None = None, to_seq: int | None = None):
    """The raw turns a compaction folded - on-demand expand, costs no context."""
    return {"items": get_manager().load_folded_range(from_seq, to_seq)}


@router.get("/summaries")
async def get_summaries():
    """Compaction summaries for the active session (Compactions panel section)."""
    return {"items": get_manager().get_summaries()}


@router.get("/system_prompt")
async def get_system_prompt():
    return {"system_prompt": get_manager().get_system_prompt()}


@router.post("/system_prompt")
async def update_system_prompt(req: SystemPromptRequest):
    get_manager().set_system_prompt(req.new_prompt)
    return {"ok": True, "length": len(req.new_prompt)}


@router.get("/inference")
async def get_inference_options():
    return get_manager().get_inference_options()


@router.post("/inference")
async def update_inference_options(req: InferenceOptionsRequest):
    get_manager().update_inference_options(req.options)
    return {"ok": True, "options": get_manager().get_inference_options()}


@router.get("/pending_confirmation")
async def get_pending_confirmation():
    """Frontend polls this to show/hide confirmation dialogs."""
    pending = get_manager().get_pending_confirmation()
    return {"pending": pending}

class GuardrailRequest(BaseModel):
    key:   str
    value: Any


@router.get("/guardrails")
async def get_guardrails():
    """Return current guardrail settings."""
    return get_manager().get_guardrails()


@router.post("/guardrails")
async def set_guardrail(req: GuardrailRequest):
    """Update a single guardrail setting."""
    get_manager().set_guardrail(req.key, req.value)
    return {"ok": True, "guardrails": get_manager().get_guardrails()}


