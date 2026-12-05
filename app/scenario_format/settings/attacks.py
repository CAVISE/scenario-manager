"""Attack definitions, kept as the user wrote them.

Attacks are free-form nested mappings that the OpenCDA generator prints key by
key, so they stay plain JSON: a model would reorder and drop keys.
"""

from collections.abc import Mapping
from typing import Annotated, Any

from pydantic import AfterValidator, JsonValue

from app.scenario_format.base import MAX_SAFE_INT


def _check_attack(attack: dict[str, Any]) -> dict[str, Any]:
    name = attack.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("each attack needs a non-empty name")
    _check_ints(attack)
    return attack


def _check_ints(value: Any) -> None:
    """Ints must fit a JavaScript number, like every int in the scenario."""
    if isinstance(value, int) and not isinstance(value, bool):
        if abs(value) > MAX_SAFE_INT:
            raise ValueError("attack numbers must be within ±2**53")
    elif isinstance(value, Mapping):
        for item in value.values():
            _check_ints(item)
    elif isinstance(value, list):
        for item in value:
            _check_ints(item)


Attack = Annotated[dict[str, JsonValue], AfterValidator(_check_attack)]
