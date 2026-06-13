# src/utils/json_utils.py

import json
import re
from typing import Optional

def extract_json_from_text(text: str) -> Optional[str]:
    """
    Robustly extracts a JSON object or list from a string that may contain
    surrounding text, code blocks, or other noise.

    Args:
        text: The string potentially containing a JSON object.

    Returns:
        The extracted JSON string, or None if no valid JSON could be found.
    """
    if not text:
        return None

    # Pattern 1: Look for JSON within ```json ... ``` or ``` ... ```
    code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL | re.IGNORECASE)
    if code_block_match:
        return code_block_match.group(1)

    # Pattern 2: Fallback to find the first complete JSON object starting with {
    json_object_match = re.search(r"(\{.*?\})", text, re.DOTALL)
    if json_object_match:
        return json_object_match.group(1)

    # If no patterns match, return None as we can't reliably find the JSON.
    return None
