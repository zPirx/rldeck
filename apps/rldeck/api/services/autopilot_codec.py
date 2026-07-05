"""LLM <-> agent_types codec. convert_to_llm lifted from dev-center ai_client.py;
from_llm_dict is the rldeck inverse (OpenAI dict -> AgentMessage) used at the
persistence boundary while the live loop stays dict-native (2b)."""
import json
from agentkern.agent_types import (UserMessage, AssistantMessage, ToolResultMessage,
                          CompactionMessage, ToolCall)


def convert_to_llm(messages):
    """Strip internal app state (+ tool 'details') into raw LLM dicts."""
    result = []
    for m in messages:
        if isinstance(m, UserMessage):
            result.append({"role": "user", "content": m.content})
        elif isinstance(m, AssistantMessage):
            d = {"role": "assistant", "content": m.content or ""}
            if m.tool_calls:
                d["tool_calls"] = [{
                    "id": tc.id, "type": "function",
                    "function": {"name": tc.name,
                                 "arguments": json.dumps(tc.args) if tc.args else (tc._raw_args or "{}")},
                } for tc in m.tool_calls]
            result.append(d)
        elif isinstance(m, ToolResultMessage):
            result.append({"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content})
        elif isinstance(m, CompactionMessage):
            result.append({"role": "user",
                           "content": "[System: Summary of earlier conversation]\n\n" + m.summary})
    if result and result[0].get("role") != "user":
        result.insert(0, {"role": "user",
                          "content": "[Continuation of prior session - see summary above.]"})
    return result


def from_llm_dict(d):
    """Inverse: one OpenAI-style history dict -> AgentMessage (for persistence)."""
    role = d.get("role")
    if role == "user":
        return UserMessage(content=d.get("content") or "")
    if role == "assistant":
        calls = []
        for tc in d.get("tool_calls") or []:
            fn = tc.get("function", {}) or {}
            raw = fn.get("arguments", "") or ""
            try:
                args = json.loads(raw) if raw else {}
            except Exception:
                args = {}
            calls.append(ToolCall(id=tc.get("id", ""), name=fn.get("name", ""),
                                  args=args, _raw_args=raw))
        return AssistantMessage(content=d.get("content") or "", tool_calls=calls)
    if role == "tool":
        return ToolResultMessage(tool_call_id=d.get("tool_call_id", ""),
                                 content=d.get("content") or "")
    return UserMessage(content=str(d.get("content", "")))
