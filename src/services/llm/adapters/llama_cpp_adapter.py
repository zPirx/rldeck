# src/services/llm/adapters/llama_cpp_adapter.py

import httpx
import json
from typing import Dict, Any, List, Optional, AsyncIterator

from .base_adapter import BaseLLMAdapter
from src.services.llm.llm_connector import LLMError

class LlamaCppAdapter(BaseLLMAdapter):
    """Adapter for connecting to a llama.cpp server with OpenAI-compatible endpoints."""

    def __init__(self, server_url: str):
        if "/v1/chat/completions" in server_url:
            self.base_server_url = server_url.rsplit("/v1/chat/completions", 1)[0]
        else:
            self.base_server_url = server_url.rstrip('/')
        self.async_client = httpx.AsyncClient(timeout=180.0)

    async def stream_completion_async(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]],
        options: Dict[str, Any]
    ) -> AsyncIterator[Dict[str, Any]]:

        target_url = f"{self.base_server_url}/v1/chat/completions"
        headers = {"Content-Type": "application/json"}

        payload: Dict[str, Any] = {
            "messages": messages,
            "temperature": options.get("temperature", 0.7),
            "stream": True,
            "stream_options": {"include_usage": True},
        }

        if tools:
            payload["tools"] = tools

        # This is where the logic for Qwen3's "thinking mode" will go in a future step.
        # It checks the 'options' dictionary for the flag.
        if options.get("enable_thinking"):
            payload["chat_template_kwargs"] = {"enable_thinking": True}
            budget = options.get("thinking_budget", -1)
            if budget > 0:
                payload["thinking_budget_tokens"] = int(budget)
        else:
            # Explicitly disable it if not requested, for clarity
            payload["chat_template_kwargs"] = {"enable_thinking": False}

        try:
            async with self.async_client.stream("POST", target_url, headers=headers, json=payload, timeout=180) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line and line.startswith('data: '):
                        json_str = line[len('data: '):]
                        if "[DONE]" in json_str:
                            break
                        try:
                            data = json.loads(json_str)
                            if data.get("choices"):
                                delta = data["choices"][0].get("delta", {})
                                yield delta
                            if data.get("usage"):
                                # patch007: emit trailing usage chunk (empty choices)
                                yield {"usage": data["usage"]}
                        except (json.JSONDecodeError, IndexError):
                            continue
        except httpx.RequestError as e:
            raise LLMError(f"Async error connecting to LLM server ({target_url}): {e}") from e
