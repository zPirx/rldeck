# qt_ui/llm_manager.py

import json
import inspect
from typing import List, Callable, Dict, Any

from src.services.llm.llm_connector import LLMConnector, LLMError

class LLMManager:
    """
    Manages the interaction with the LLM, including prompt engineering for tool use.
    """
    def __init__(self, server_url: str = "http://localhost:8080/completion"):
        self.connector = LLMConnector(server_url=server_url)

    def get_llm_action(self, user_prompt: str, tools: List[Callable]) -> Dict[str, Any]:
        """
        Generates a prompt for the LLM to select a tool and returns the chosen action.

        Args:
            user_prompt: The user's request.
            tools: A list of callable functions that the LLM can use.

        Returns:
            A dictionary representing the chosen tool and its arguments, e.g.,
            {'tool_name': 'tool_load_preset', 'arguments': {'preset_name': 'dqn_standard_snake'}}
        """
        system_prompt = self._create_system_prompt(tools)

        # Structure the request as a chat conversation for better model adherence
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        try:
            # Use the 'messages' argument for the chat-based completion
            response_str = self.connector.get_completion(
                messages=messages,
                json_mode=True,
                temperature=0.1 # Low temperature for reliable tool selection
            )
            if not response_str:
                raise LLMError("LLM returned an empty response.")

            # The response might be inside a markdown block
            if response_str.startswith("```json"):
                response_str = response_str.strip("```json\n` ")

            action_dict = json.loads(response_str)
            return self._validate_action(action_dict, tools)

        except (LLMError, json.JSONDecodeError) as e:
            print(f"[LLMManager] Error: {e}")
            return {"tool_name": "error", "arguments": {"message": str(e)}}
        except Exception as e:
            print(f"[LLMManager] Unexpected Error: {e}")
            return {"tool_name": "error", "arguments": {"message": f"An unexpected error occurred: {e}"}}

    def _create_system_prompt(self, tools: List[Callable]) -> str:
        """
        Creates the system prompt with tool definitions.
        """
        prompt = (
            "You are a helpful AI assistant integrated into a reinforcement learning IDE. "
            "Your goal is to help the user by calling the available tools. "
            "Based on the user's request, choose the single best tool to call. "
            "You must respond with a single JSON object in the following format: "
            '''{"tool_name": "<name_of_the_tool>", "arguments": {"<arg_name>": "<arg_value>"}}'''
            "\nDo not add any other text, explanations, or markdown formatting. Your entire response must be only the JSON object."
            "\n\nHere are the available tools:"
        )
        for tool in tools:
            prompt += self._format_tool_signature(tool)
        return prompt

    def _format_tool_signature(self, tool: Callable) -> str:
        """
        Formats a function's signature and docstring for the prompt.
        """
        sig = inspect.signature(tool)
        doc = inspect.getdoc(tool) or "No description available."
        return f"\n- `{tool.__name__}{sig}`: {doc}"

    def _validate_action(self, action: Dict[str, Any], tools: List[Callable]) -> Dict[str, Any]:
        """
        Validates the LLM's chosen action against the available tools.
        """
        tool_names = [t.__name__ for t in tools]
        if "tool_name" not in action or "arguments" not in action:
            raise LLMError(f"Invalid JSON format from LLM. Missing 'tool_name' or 'arguments'. Response: {action}")

        if action["tool_name"] not in tool_names:
            raise LLMError(f"LLM chose a non-existent tool: '{action['tool_name']}'. Available tools: {tool_names}")

        # Further validation could check argument types, etc.
        return action
