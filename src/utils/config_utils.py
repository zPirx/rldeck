# src/utils/config_utils.py

import math
from typing import Any, Optional, Dict
from decimal import Decimal, getcontext

# Set precision for Decimal operations.
getcontext().prec = 28

def _format_decimal_to_plain_string(dec: Decimal) -> str:
    """
    Formats a Decimal object into a plain string, avoiding scientific notation.
    """
    # Format to a fixed-point string with high precision
    formatted_str = f"{dec:f}"
    # If it has a decimal point, remove trailing zeros, then the point if it's last
    if '.' in formatted_str:
        return formatted_str.rstrip('0').rstrip('.')
    return formatted_str


def coerce_value(new_value_untyped: Any, original_value: Any) -> Any:
    """Tries to coerce a new value to the type of an original value."""
    try:
        if isinstance(original_value, bool):
            if isinstance(new_value_untyped, str):
                return new_value_untyped.lower() in ('true', '1', 'yes', 'y')
            return bool(new_value_untyped)
        elif isinstance(original_value, int):
            return int(float(new_value_untyped))
        elif isinstance(original_value, float):
            return float(new_value_untyped)
        else:
            return str(new_value_untyped)
    except (ValueError, TypeError):
        return new_value_untyped

def calculate_step_sizes(value_str: str) -> Dict[str, Decimal]:
    """
    Calculates the base, shift, and ctrl step sizes for a given numerical string.

    Returns:
        A dictionary with 'normal', 'shift', and 'ctrl' Decimal step values.
    """
    try:
        val_dec = Decimal(value_str)
        num_tuple = val_dec.as_tuple()
        if num_tuple.exponent >= 0: # Integer-like
            base_step = Decimal("1")
        else: # Has decimals
            base_step = Decimal("1e" + str(num_tuple.exponent))

        return {
            "normal": base_step,
            "shift": base_step * 10,
            "ctrl": base_step / 10
        }
    except Exception:
        # Fallback for non-numeric strings
        return {
            "normal": Decimal("1"),
            "shift": Decimal("10"),
            "ctrl": Decimal("0.1")
        }

def adjust_value_with_keys(current_value_str: str, key_name: str, step_sizes: Dict[str, Decimal]) -> Optional[str]:
    """
    Adjusts a string representation of a number or boolean using pre-calculated step sizes.
    """
    # Handle Boolean Toggling
    if current_value_str.lower() in ['true', 'false']:
        if "up" in key_name or "down" in key_name:
            return str(not (current_value_str.lower() == 'true'))
        return None

    try:
        current_value_dec = Decimal(current_value_str)
    except Exception:
        return None # Not a valid number

    # Determine which step to use based on key modifiers
    if "shift" in key_name:
        step = step_sizes.get("shift", Decimal("10"))
    elif "ctrl" in key_name:
        step = step_sizes.get("ctrl", Decimal("0.1"))
    else:
        step = step_sizes.get("normal", Decimal("1"))

    # Apply direction
    if "up" in key_name:
        new_value_dec = current_value_dec + step
    elif "down" in key_name:
        new_value_dec = current_value_dec - step
    else:
        return None

    # Use the robust formatting function to guarantee plain string output.
    return _format_decimal_to_plain_string(new_value_dec)
