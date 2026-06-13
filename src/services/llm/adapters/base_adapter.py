# src/services/llm/adapters/base_adapter.py

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, AsyncIterator

class BaseLLMAdapter(ABC):
    """
    Abstract base class for all LLM API connectors. It defines a standard
    interface for the application to interact with different model backends.
    """

    @abstractmethod
    async def stream_completion_async(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]],
        options: Dict[str, Any]
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Streams a completion from the model.

        Args:
            messages: The conversation history.
            tools: A list of tools the model can use, in OpenAI format.
            options: A dictionary of other parameters, e.g., temperature,
                     or model-specific flags like 'enable_thinking'.

        Yields:
            A dictionary for each chunk of the response, representing the delta.
        """
        # This is an abstract method, so it must be implemented by subclasses.
        # The 'yield' here makes Python recognize it as an async generator.
        if False:
            yield {}
