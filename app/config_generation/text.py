"""Numbers and strings printed the way the editor's JavaScript prints them;
Python's str() and format() differ (20.0, 1e-07, banker's rounding of ties).
"""

import json
import math
import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.config_generation.generator import GenerationError
from app.scenario_format.entities import Position

# Characters YAML readers refuse or read as line breaks, and lone surrogates,
# which Python cannot encode; JSON.stringify escapes the surrogates the same way.
_UNPRINTABLE = re.compile("[\x7f-\x9f  \ud800-\udfff￾￿]")
_PLAIN_YAML_STRING = re.compile(r"[A-Za-z_][A-Za-z0-9_./]*")
_YAML_KEYWORDS = frozenset({"true", "false", "null", "yes", "no", "on", "off", "~"})


class NumberOutOfRangeError(GenerationError):
    """A computed number has no finite JavaScript representation."""

    def __init__(self, value: float):
        super().__init__(
            f"{value} is out of range", code="generation.number_out_of_range"
        )


def json_string(value: str) -> str:
    """A double-quoted string any JSON or YAML reader accepts."""
    quoted = json.dumps(value, ensure_ascii=False)
    return _UNPRINTABLE.sub(lambda match: f"\\u{ord(match.group()):04x}", quoted)


def js_number(value: float) -> str:
    """Number#toString: shortest round-trip digits in the ECMAScript layout.

    Raises NumberOutOfRangeError for NaN and infinities; the editor printed
    those as text no reader takes for a number.
    """
    number = float(value)
    if not math.isfinite(number):
        raise NumberOutOfRangeError(number)
    if number == 0:
        return "0"
    sign = "-" if number < 0 else ""
    mantissa, _, exponent = repr(abs(number)).partition("e")
    integer, _, fraction = mantissa.partition(".")
    if fraction == "0":
        fraction = ""
    digits = (integer + fraction).lstrip("0").rstrip("0") or "0"
    if integer != "0":
        point = len(integer) + int(exponent or 0)
    else:
        point = int(exponent or 0) - (len(fraction) - len(fraction.lstrip("0")))
    count = len(digits)
    if count <= point <= 21:
        text = digits + "0" * (point - count)
    elif 0 < point <= 21:
        text = f"{digits[:point]}.{digits[point:]}"
    elif -6 < point <= 0:
        text = "0." + "0" * -point + digits
    else:
        power = point - 1
        mantissa_text = digits[0] + (f".{digits[1:]}" if count > 1 else "")
        text = f"{mantissa_text}e{'+' if power >= 0 else '-'}{abs(power)}"
    return sign + text


def js_fixed(value: float, digits: int) -> str:
    """Number#toFixed: exact decimal value, ties rounded away from zero."""
    number = float(value)
    if not math.isfinite(number) or abs(number) >= 1e21:
        return js_number(number)
    if number == 0:
        number = 0.0  # -0 prints without a sign
    rounded = Decimal(number).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)
    return f"{rounded:.{digits}f}"


def js_fixed_xyz(position: Position) -> str:
    return ", ".join(
        js_fixed(value, 2) for value in (position.x, position.y, position.z)
    )


def js_value(value: Any) -> str:
    """`${value}` for the scalars the generators interpolate."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return js_number(value)
    return str(value)


def _yaml_number(value: float) -> str:
    """js_number, except exponents get the dot and sign YAML 1.1 needs:
    PyYAML reads JavaScript's `1e-7` as a string, but `1.0e-7` as a float."""
    text = js_number(value)
    mantissa, marker, power = text.partition("e")
    if marker and "." not in mantissa:
        return f"{mantissa}.0e{power}"
    return text


def yaml_scalar(value: Any) -> str:
    """A YAML scalar the way opencda.ts prints one: plain when safe, else JSON."""
    if isinstance(value, str):
        plain = _PLAIN_YAML_STRING.fullmatch(value) is not None
        if plain and value.lower() not in _YAML_KEYWORDS:
            return value
        return json_string(value)
    if value is None or isinstance(value, bool):
        return js_value(value)
    if isinstance(value, (int, float)):
        return _yaml_number(value)
    return json_string(value)


def omnet_string(value: str) -> str:
    """A quoted OMNeT++ ini string; the editor printed it without escaping."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def js_json(value: Any, level: int = 0) -> str:
    """JSON.stringify(value, null, 2) for JSON-like data nested `level` deep."""
    if value is None or isinstance(value, (bool, int, float)):
        return js_value(value)
    if isinstance(value, str):
        return json_string(value)
    pad = "  " * (level + 1)
    end = "  " * level
    if isinstance(value, (list, tuple)):
        if not value:
            return "[]"
        items = (pad + js_json(item, level + 1) for item in value)
        return "[\n" + ",\n".join(items) + f"\n{end}]"
    if isinstance(value, dict):
        if not value:
            return "{}"
        entries = (
            f"{pad}{json_string(str(key))}: " + js_json(item, level + 1)
            for key, item in value.items()
        )
        return "{\n" + ",\n".join(entries) + f"\n{end}}}"
    raise TypeError(f"cannot serialize {type(value).__name__}")
