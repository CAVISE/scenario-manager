"""Attack definitions, kept as the user wrote them.

Attacks are free-form nested mappings written into the OpenCDA config as they
are, so they stay plain JSON: a model would reorder and drop keys.
"""

from typing import Annotated, Any

from pydantic import AfterValidator, JsonValue


def _check_attack(attack: dict[str, Any]) -> dict[str, Any]:
    name = attack.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("each attack needs a non-empty name")
    return attack


Attack = Annotated[dict[str, JsonValue], AfterValidator(_check_attack)]
