"""Format 1 objects → format 2.

Only what changed shape is converted here; unknown keys and invalid values
are dropped by the lenient validation that reads the result.
"""

from collections.abc import Callable, Mapping
from contextlib import suppress
from typing import Any

from app.scenario_format.entities import CarV2x, RsuSensing

# The editor stores car angles as floor(radians * 57.32).
_LEGACY_DEGREES_PER_RADIAN = 57.32


def _set(item: Mapping[str, Any]) -> dict[str, Any]:
    """The keys that hold a value; null means 'not set' in format 1."""
    return {key: value for key, value in item.items() if value is not None}


def _nest(item: dict[str, Any], prefix: str, keys: Mapping[str, Any]) -> dict[str, Any]:
    """Moves `prefix + key` entries of `item` into a dict of their own."""
    return {key: item.pop(prefix + key) for key in keys if prefix + key in item}


def _car(item: Mapping[str, Any]) -> dict[str, Any]:
    car = _set(item)
    color = car.pop("color", None)
    if isinstance(color, int) and not isinstance(color, bool):
        car["color"] = format(color & 0xFFFFFF, "06x")
    rotation = car.pop("rotation", None)
    if isinstance(rotation, (int, float)) and not isinstance(rotation, bool):
        with suppress(OverflowError):
            car["rotation"] = rotation / _LEGACY_DEGREES_PER_RADIAN
    if v2x := _nest(car, "opencda_v2x_", CarV2x.model_fields):
        car["opencda_v2x"] = v2x
    return car


def _rsu(item: Mapping[str, Any]) -> dict[str, Any]:
    rsu = _set(item)
    if rsu.get("model") != "traffic-light":
        rsu.pop("model", None)
    if sensing := _nest(rsu, "opencda_", RsuSensing.model_fields):
        rsu["opencda_sensing"] = sensing
    return rsu


def _building(item: Mapping[str, Any]) -> dict[str, Any]:
    # The editor restores buildings at half scale.
    return {**_set(item), "scale": 0.5}


LEGACY_UPGRADES: dict[str, Callable[[Mapping[str, Any]], dict[str, Any]]] = {
    "car": _car,
    "RSU": _rsu,
    "pedestrian": _set,
    "building": _building,
}
"""Format 1 path item → format 2, by the vehicle of its group."""
