# src/services/llm/llm_connector.py

import asyncio
from typing import Dict, Any, List, Optional, AsyncIterator

from .adapters.base_adapter import BaseLLMAdapter

class LLMError(Exception):
    pass

class LLMConnector:
    """
    Manages the connection to an LLM by holding and delegating to a
    specific adapter (e.g., LlamaCppAdapter, ClaudeAdapter).
    """
    def __init__(self, adapter: BaseLLMAdapter):
        self.adapter = adapter

    async def stream_completion_async(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        options: Optional[Dict[str, Any]] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Delegates the streaming call to the currently active adapter.
        """
        # Ensure options is a dict for the adapter
        effective_options = options or {}

        async for delta in self.adapter.stream_completion_async(messages, tools, effective_options):
            yield delta

    # This synchronous method is kept for compatibility with the non-TUI parts of the app
    def get_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        json_mode: bool = False
    ) -> str:
        """
        A synchronous, blocking wrapper to get a complete TEXT response.
        """
        full_content = ""
        try:
            async def collect_stream():
                nonlocal full_content
                options = {"temperature": temperature, "json_mode": json_mode}
                async for delta in self.stream_completion_async(messages=messages, tools=None, options=options):
                    if delta.get("content"):
                        full_content += delta["content"]

            asyncio.run(collect_stream())
            return full_content
        except LLMError as e:
            raise e
