"""JavaScript semantics the editor's SUMO routing relies on.

Routes must match the editor's exactly, so whitespace, Number() and
Math.hypot behave here as they do in V8, not as in Python.
"""

import math
import re

_JS_WHITESPACE = (
    "\t\n\v\f\r \u00a0\u1680"
    + "".join(chr(code) for code in range(0x2000, 0x200B))
    + "\u2028\u2029\u202f\u205f\u3000\ufeff"
)
WHITESPACE = f"[{re.escape(_JS_WHITESPACE)}]"
"""The regular expression class `\\s` of JavaScript."""
_WHITESPACE_RUN = re.compile(f"{WHITESPACE}+")
# Written so that a failed match is linear: shape attributes come from uploads.
_DECIMAL = re.compile(
    r"[+-]?(?:Infinity|(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)"
)
_NON_DECIMAL = re.compile(r"0(?:[xX]([0-9a-fA-F]+)|[oO]([0-7]+)|[bB]([01]+))")


def js_trim(value: str) -> str:
    """String#trim."""
    return value.strip(_JS_WHITESPACE)


def js_split_whitespace(value: str) -> list[str]:
    """String#split(/\\s+/), empty pieces included."""
    return _WHITESPACE_RUN.split(value)


def js_words(value: str | None) -> list[str]:
    """`value?.trim().split(/\\s+/).filter(Boolean) ?? []`."""
    return [word for word in js_split_whitespace(js_trim(value or "")) if word]


def js_to_number(text: str) -> float:
    """Number(text) for a string."""
    value = js_trim(text)
    if not value:
        return 0.0
    if _DECIMAL.fullmatch(value):
        return float(value.replace("Infinity", "inf"))
    match = _NON_DECIMAL.fullmatch(value)
    if match is None:
        return math.nan
    hexadecimal, octal, binary = match.groups()
    digits, radix = (
        (hexadecimal, 16) if hexadecimal else (octal, 8) if octal else (binary, 2)
    )
    try:
        return float(int(digits, radix))
    except OverflowError:
        return math.inf


def js_hypot(a: float, b: float) -> float:
    """Math.hypot(a, b) as V8 computes it (Kahan-compensated, scaled)."""
    x, y = abs(a), abs(b)
    largest = max(x, y)
    if largest == math.inf:
        return math.inf
    if largest == 0:
        return 0.0
    total = compensation = 0.0
    for value in (x, y):
        scaled = value / largest
        term = scaled * scaled - compensation
        updated = total + term
        compensation = (updated - total) - term
        total = updated
    return math.sqrt(total) * largest
