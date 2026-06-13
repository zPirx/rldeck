import json
from typing import Dict, Any, Optional, Type
from pydantic import BaseModel

# Import the actual classes from your current schema
from src.config.schema import (
    MetadataConfig, GameSetupConfig, RuleSetConfig,
    AgentConfig, TrainerConfig, FeatureExtractorConfig
)
from src.models.model_configs import (
    StandardMLPNetworkConfig, AttentionMLPNetworkConfig,
    ActorNetworkConfig, CriticNetworkConfig
)

def get_pydantic_model_json_schema_for_llm(pydantic_model_class: Type[BaseModel]) -> str:
    """Generates a simplified JSON schema for the LLM to understand the expected structure."""
    try:
        # Using Pydantic v2 model_json_schema
        schema_dict = pydantic_model_class.model_json_schema()

        simplified_props: Dict[str, Dict[str, Any]] = {}
        if "properties" in schema_dict:
            for prop_name, prop_details in schema_dict["properties"].items():
                # Extract basic type info
                prop_type = prop_details.get("type", "any")

                # Handle cases where type might be in 'anyOf' (common for Optionals)
                if prop_type == "any" and "anyOf" in prop_details:
                    types = [t.get("type") for t in prop_details["anyOf"] if t.get("type") != "null"]
                    prop_type = types[0] if types else "any"

                simplified_props[prop_name] = {
                    "type": prop_type,
                    "description": prop_details.get("description", ""),
                    "default": prop_details.get("default", "None"),
                }
                if "enum" in prop_details:
                    simplified_props[prop_name]["enum"] = prop_details["enum"]

        output_schema = {
            "title": schema_dict.get("title", pydantic_model_class.__name__),
            "properties": simplified_props
        }

        return json.dumps(output_schema, indent=2)
    except Exception as e:
        return json.dumps({"error": f"Schema generation failed: {str(e)}"})

# Note the use of double curly braces {{ }} to escape them for the .format() call
PRESET_GENERATION_SYSTEM_PROMPT_HEADER = """
You are an expert AI agent designer for reinforcement learning. Your task is to generate a complete JSON configuration for a training run.
Output ONLY a single, valid JSON object. Do NOT include explanations or markdown blocks.
The object MUST strictly follow the structure of the provided RunConfig schema.
"""

PRESET_GENERATION_SCHEMA_TEMPLATE = """
Target Game: "{game_name}"
Agent Context: "{agent_type_context}"

--- COMPONENT SCHEMAS ---

1. Metadata (metadata):
{metadata_schema}

2. Game Setup (game_setup):
Includes grid size and ruleset-specific settings.
{game_setup_schema}

3. Agent Config (agent):
Defines the algorithm and the 'perception' (list of feature extractors).
{agent_schema}

4. Trainer Config (training):
{trainer_schema}

5. Available Networks (networks):
The 'agent' section will refer to one of these by ID.
- Standard MLP: {feedforward_schema}
- Attention MLP: {attention_schema}
- MARL Actor: {actor_marl_schema}
- MARL Critic: {critic_marl_schema}
"""

PRESET_GENERATION_INSTRUCTION_FOOTER = """
--- FINAL INSTRUCTIONS ---
- Set 'game_name' to "{game_name}".
- If agent context is 'multi', use MARL-compatible algorithms and architectures.
- 'perception' must be a list of FeatureExtractorConfig objects.
- Ensure 'network' in the agent config matches a key you create in 'networks'.
- Return ONLY the JSON object.
"""

def format_preset_generation_prompt(
    game_name: str,
    agent_type_context: str,
    user_intent: str,
    existing_config: Optional[Dict[str, Any]] = None
) -> str:
    """Assembles the full prompt for the LLM."""

    # Generate schemas for all core components
    schemas = {
        "metadata_schema": get_pydantic_model_json_schema_for_llm(MetadataConfig),
        "game_setup_schema": get_pydantic_model_json_schema_for_llm(GameSetupConfig),
        "agent_schema": get_pydantic_model_json_schema_for_llm(AgentConfig),
        "trainer_schema": get_pydantic_model_json_schema_for_llm(TrainerConfig),
        "feedforward_schema": get_pydantic_model_json_schema_for_llm(StandardMLPNetworkConfig),
        "attention_schema": get_pydantic_model_json_schema_for_llm(AttentionMLPNetworkConfig),
        "actor_marl_schema": get_pydantic_model_json_schema_for_llm(ActorNetworkConfig),
        "critic_marl_schema": get_pydantic_model_json_schema_for_llm(CriticNetworkConfig),
    }

    # Format the schema section
    schema_section = PRESET_GENERATION_SCHEMA_TEMPLATE.format(
        game_name=game_name,
        agent_type_context=agent_type_context,
        **schemas
    )

    # Build user context
    user_request_section = f"\nUSER INTENT: {user_intent}\n"

    existing_config_section = ""
    if existing_config:
        existing_config_section = f"\nEXISTING CONFIG TO MODIFY:\n{json.dumps(existing_config, indent=2)}\n"

    footer_section = PRESET_GENERATION_INSTRUCTION_FOOTER.format(game_name=game_name)

    full_prompt = (
        PRESET_GENERATION_SYSTEM_PROMPT_HEADER +
        schema_section +
        user_request_section +
        existing_config_section +
        footer_section +
        "\nRESULTING JSON CONFIGURATION:\n"
    )

    return full_prompt
