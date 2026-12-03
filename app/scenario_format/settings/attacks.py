"""Attack definitions, kept as the user wrote them.

Attacks are free-form nested mappings that the OpenCDA generator prints key by
key, so they stay plain JSON: a model would reorder and drop keys.
"""

from collections.abc import Mapping
from typing import Any

_STAGE_TYPES = ("sniffer", "dropper", "replayer", "spoofer")


_MAX_SAFE_INT = 2**53


def normalize_attack(attack: dict[str, Any]) -> dict[str, Any]:
    """The attack as the editor normalises it (mergeSimConfigWithDefaults)."""
    name = attack.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("each attack needs a non-empty name")
    _check_ints(attack)
    # An existing 'stages' key keeps its position; a missing one goes last.
    return {**attack, "stages": _normalize_stages(attack.get("stages"))}


def _normalize_stages(value: Any) -> list[dict[str, Any]]:
    """One level of nesting is flattened, non-mappings are dropped and known
    stage types are lower-cased."""
    if not isinstance(value, list):
        return []
    stages = []
    for item in value:
        for candidate in item if isinstance(item, list) else [item]:
            if not isinstance(candidate, Mapping):
                continue
            stage = dict(candidate)
            kind = stage.get("type")
            if isinstance(kind, str) and kind.lower() in _STAGE_TYPES:
                stage["type"] = kind.lower()
            stages.append(stage)
    return stages


def _check_ints(value: Any) -> None:
    """Ints must fit a JavaScript number, like every int in the scenario."""
    if isinstance(value, int) and not isinstance(value, bool):
        if abs(value) > _MAX_SAFE_INT:
            raise ValueError("attack numbers must be within ±2**53")
    elif isinstance(value, Mapping):
        for item in value.values():
            _check_ints(item)
    elif isinstance(value, list):
        for item in value:
            _check_ints(item)
