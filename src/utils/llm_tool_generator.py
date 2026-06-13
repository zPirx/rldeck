# src/utils/llm_tool_generator.py
import inspect
from typing import Callable, Dict, Any, List, get_origin, get_args, Optional, Union
import re
import asyncio

def _get_json_schema_type(param_type: Any) -> Dict[str, Any]:
    """Converts a Python type hint to an OpenAPI/JSON Schema type definition."""
    # Handle Optional[T] and Union[T, None]
    if get_origin(param_type) is Union:
        args = get_args(param_type)
        if type(None) in args:
            non_optional_args = [arg for arg in args if arg is not type(None)]
            if len(non_optional_args) == 1:
                return _get_json_schema_type(non_optional_args[0])
            elif len(non_optional_args) > 1:
                # Fallback for complex unions: treat as string
                return {"type": "string", "description": f"Union type: {non_optional_args}"}

    # Handle built-in types
    if param_type is str:
        return {"type": "string"}
    elif param_type is int:
        return {"type": "integer"}
    elif param_type is float:
        return {"type": "number"}
    elif param_type is bool:
        return {"type": "boolean"}
    elif get_origin(param_type) is list or param_type is List:
        item_type = get_args(param_type)[0] if get_args(param_type) else str
        # For simplicity in tool generation, we use 'string' for item type if not specified
        return {"type": "array", "items": _get_json_schema_type(item_type)}
    elif get_origin(param_type) is dict or param_type is Dict:
        return {"type": "object"}

    # Fallback for complex/unknown types
    return {"type": "string"}


def _heuristic_type_inference(desc: str) -> Any:
    """Heuristically infers a Python type from a parameter description."""
    desc = desc.lower()
    if "string" in desc or "id" in desc or "name" in desc or "path" in desc:
        return str
    elif "number" in desc or "float" in desc:
        return float
    elif "integer" in desc or "int" in desc:
        return int
    elif "boolean" in desc or "bool" in desc:
        return bool
    elif "list" in desc or "array" in desc:
        return List[str] # Default to list of strings for simplicity
    return str # Default to string


def generate_tool_schema_from_method(method: Callable) -> Dict[str, Any]:
    """
    Generates an OpenAI-compatible tool schema from a Python method's docstring.

    The method name must be prefixed with `_tool_`.
    The method's docstring is used for description and parameter descriptions.
    The method must take arguments: `self` and `args: Dict[str, Any]`.
    """

    if not method.__name__.startswith("_tool_"):
        raise ValueError(f"Method name must start with '_tool_': {method.__name__}")

    tool_name = method.__name__[6:]

    # 1. Parse Docstring for Descriptions
    doc = inspect.getdoc(method) or ""

    overall_description = doc.split('\n\n')[0].strip() if doc else f"Executes the {tool_name} action."

    # Extract parameter descriptions (lines starting with '- <param>:')
    param_descriptions = {}
    param_desc_lines = re.findall(r'-\s*(\w+)\s*:\s*(.*)', doc)
    for name, desc in param_desc_lines:
        param_descriptions[name.strip()] = desc.strip()

    # 2. Assume all documented parameters are inside the input 'args' Dict
    tool_parameters = {
        "type": "object",
        "properties": {}
    }

    required_params = []

    for name, desc in param_descriptions.items():
        # Heuristically infer type
        param_type = _heuristic_type_inference(desc)

        schema = _get_json_schema_type(param_type)
        schema["description"] = desc

        # Assume parameters are required unless description explicitly says 'optional'
        if "optional" not in desc.lower() and "if needed" not in desc.lower() and "if any" not in desc.lower():
            required_params.append(name)

        tool_parameters["properties"][name] = schema

    # 3. Final Construction
    tool_schema = {
        "type": "function",
        "function": {
            "name": tool_name,
            "description": overall_description,
            "parameters": tool_parameters
        }
    }

    if required_params:
        tool_schema["function"]["parameters"]["required"] = required_params

    return tool_schema


def generate_tool_schemas_from_module(module: Any) -> List[Dict[str, Any]]:
    """
    Scans a module for methods prefixed with `_tool_` and generates tool schemas.
    """
    tools = []
    for name, method in inspect.getmembers(module, inspect.isfunction):
        if name.startswith("_tool_"):
            try:
                tools.append(generate_tool_schema_from_method(method))
            except ValueError as e:
                print(f"Warning: Skipping tool generation for {name}: {e}")
            except Exception as e:
                print(f"Error during tool generation for {name}: {e}")

    return tools
