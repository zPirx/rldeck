# src/services/llm/preset_generator.py

import json
from typing import Dict, Optional, Any
import logging

from .llm_connector import LLMConnector, LLMError
from .prompt_templates import format_preset_generation_prompt
from src.utils.json_utils import extract_json_from_text # <-- Import new utility

class LLMPresetGenerator:
    def __init__(self, llm_connector: LLMConnector, default_configs_base_path: Optional[str] = None):
        self.llm = llm_connector
        self.default_configs_base_path = default_configs_base_path

    def generate_preset_config(self,
                               user_intent: str,
                               game_name: str,
                               agent_type_context: str,
                               existing_config_to_modify: Optional[Dict[str, Any]] = None,
                               llm_temperature: float = 0.3,
                               attempt_json_mode: bool = True
                               ) -> Optional[Dict[str, Any]]:

        prompt_messages = [
            {"role": "system", "content": "You are an expert AI agent designer. Your task is to generate a complete JSON configuration preset based on the user's intent. Output ONLY a single, valid JSON object."},
            {"role": "user", "content": format_preset_generation_prompt(
                game_name=game_name,
                agent_type_context=agent_type_context,
                user_intent=user_intent,
                existing_config=existing_config_to_modify
            )}
        ]

        try:
            llm_response_str = self.llm.get_completion(
                prompt_messages,
                temperature=llm_temperature,
                json_mode=attempt_json_mode
            )
        except LLMError as e:
            logging.error(f"[LLMPresetGenerator] LLM call failed: {e}")
            return None

        if not llm_response_str:
            logging.warning("[LLMPresetGenerator] LLM did not return a response.")
            return None

        # --- REFACTORED JSON EXTRACTION ---
        json_str_candidate = extract_json_from_text(llm_response_str)

        if not json_str_candidate:
            logging.error("[LLMPresetGenerator] Failed to extract any JSON from the LLM response.")
            logging.debug(f"LLM Raw Response:\n---\n{llm_response_str[:1000]}...\n---")
            return None

        try:
            generated_config_dict = json.loads(json_str_candidate)
            logging.info("[LLMPresetGenerator] Successfully parsed JSON from LLM response.")
            return generated_config_dict
        except json.JSONDecodeError as e:
            logging.error(f"[LLMPresetGenerator] Failed to decode JSON from LLM response: {e}")
            logging.debug(f"LLM JSON Candidate:\n---\n{json_str_candidate[:1000]}...\n---")
            return None
