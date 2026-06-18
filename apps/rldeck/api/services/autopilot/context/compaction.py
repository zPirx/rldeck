"""Compaction primitives (ported subset of dev-center compaction.py, patch030).
Pure dataclass-domain helpers: per-message token estimate, the cut-point finder
(self-contained-tail + head-floor aware), and the summarizer serializer. The
ASYNC summarizer + the pre-call driver are patch031 (rldeck adapter, not the
dev-center sync requests). system/skills token fns NOT ported: no skills system
yet, and the manager owns the single size number (006/007)."""
import json
from apps.rldeck.api.services.autopilot.agent_types import (
    UserMessage, AssistantMessage, ToolResultMessage, CompactionMessage,
)


def extract_file_ops(messages):
    """Read/modified file paths from tool calls in a message list."""
    read_files, modified_files = set(), set()
    for msg in messages:
        if isinstance(msg, AssistantMessage):
            for tc in msg.tool_calls:
                if tc.name in ("read_file", "search_file_content"):
                    read_files.add(tc.args.get("path") or tc.args.get("directory", ""))
                elif tc.name in ("write_file", "apply_patch", "replace_regex", "replace_text"):
                    modified_files.add(tc.args.get("path", ""))
    return list(filter(None, read_files)), list(filter(None, modified_files))


def _heuristic_tokens(m):
    """len//4 fallback when the tokenizer is unavailable."""
    if isinstance(m, UserMessage):
        return len(str(m.content)) // 4
    elif isinstance(m, AssistantMessage):
        t = len(m.content or "") // 4
        if m.thinking:
            t += len(m.thinking) // 4
        for tc in m.tool_calls:
            t += len(tc.name) + len(json.dumps(tc.args)) // 4
        return t
    elif isinstance(m, ToolResultMessage):
        return len(m.content or "") // 4
    elif isinstance(m, CompactionMessage):
        return len(m.summary or "") // 4
    return 50


def estimate_tokens(m):
    """Per-message estimate. Prefers the rldeck tokenizer (006/007); falls back
    to len//4. NEVER raises."""
    try:
        from apps.rldeck.api.services.autopilot.context.tokenizer import get_counter
        return get_counter("qwen3").count_message(m)
    except Exception:
        return _heuristic_tokens(m)


def _tool_call_ids(msg):
    out = set()
    if isinstance(msg, AssistantMessage):
        for tc in getattr(msg, "tool_calls", []) or []:
            tid = getattr(tc, "id", None)
            if tid:
                out.add(tid)
    return out


def _tail_is_self_contained(messages, cut):
    """True iff every kept tool_result (index >= cut) has its issuing assistant
    also kept (no orphaned result referencing a folded call)."""
    kept_call_ids = set()
    for m in messages[cut:]:
        kept_call_ids |= _tool_call_ids(m)
    for m in messages[cut:]:
        if isinstance(m, ToolResultMessage):
            tcid = getattr(m, "tool_call_id", "") or ""
            if tcid and tcid not in kept_call_ids:
                return False
    return True


def resolve_effective_cut(messages, candidate_cut, proposed):
    """Agent keep-from layer: the agent may only PROTECT more recent turns -
    pull the cut EARLIER than the deterministic candidate, never fold closer.
    Snap the proposed index back to a turn start; ignore out-of-range."""
    if not isinstance(proposed, int):
        return candidate_cut
    if not (0 < proposed < candidate_cut):
        return candidate_cut
    snapped = proposed
    for k in range(proposed, 0, -1):
        if isinstance(messages[k], UserMessage):
            snapped = k
            break
    return max(1, snapped)


def find_cut_point(messages, keep_recent_tokens, keep_head_turns=0):
    """Index to cut at; messages BEFORE it are summarized. Snap forward to a
    UserMessage, pull back so the kept tail orphans no tool_result, never
    folding the first keep_head_turns raw turns (a leading standing
    CompactionMessage is not counted toward the head)."""
    head_floor = 0
    if keep_head_turns and keep_head_turns > 0:
        counted = 0
        for idx, m in enumerate(messages):
            if isinstance(m, CompactionMessage):
                continue
            counted += 1
            head_floor = idx + 1
            if counted >= keep_head_turns:
                break

    accumulated = 0
    cut = 0
    for i in range(len(messages) - 1, -1, -1):
        accumulated += estimate_tokens(messages[i])
        if accumulated > keep_recent_tokens:
            cut = i
            for j in range(i, len(messages)):
                if isinstance(messages[j], UserMessage):
                    cut = j
                    break
            else:
                cut = i
                # 085: no forward UserMessage -> snap BACK to this turn's start
                for k in range(i, head_floor - 1, -1):
                    if isinstance(messages[k], UserMessage):
                        cut = k
                        break
            break
    else:
        return 0

    while cut > head_floor and not _tail_is_self_contained(messages, cut):
        cut -= 1
    if cut < head_floor:
        cut = head_floor
    return cut


def serialize_conversation(messages):
    """Flatten rich history into a dense string for the summarizer LLM."""
    lines = []
    for m in messages:
        if isinstance(m, UserMessage):
            lines.append(f"[User]: {m.content}")
        elif isinstance(m, AssistantMessage):
            if m.thinking:
                lines.append(f"[Assistant thinking]: {m.thinking[:100]}... (truncated)")
            if m.content:
                lines.append(f"[Assistant]: {m.content}")
            if m.tool_calls:
                calls = "; ".join(
                    f"{tc.name}({', '.join(f'{k}={repr(v)}' for k, v in tc.args.items())})"
                    for tc in m.tool_calls
                )
                lines.append(f"[Assistant tool calls]: {calls}")
        elif isinstance(m, ToolResultMessage):
            truncated = m.content[:2000]
            lines.append(f"[Tool result]: {truncated}")
        elif isinstance(m, CompactionMessage):
            lines.append(f"[Earlier summary]: {m.summary}")
    return "\n".join(lines)
