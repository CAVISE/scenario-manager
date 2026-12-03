"""Format 1 objects → format 2, as the editor's scenarioLoadHandler.ts reads them.

Unlike the editor, saved car overrides (opencda_max_speed, opencda_v2x_*, …)
are kept: the editor drops them on load, which loses what the user set.
"""

from collections.abc import Callable, Mapping
from contextlib import suppress
from typing import Any

# The editor stores car angles as floor(radians * 57.32).
_LEGACY_DEGREES_PER_RADIAN = 57.32

_CAR_KEYS = (
    "x",
    "y",
    "z",
    "model",
    "scale",
    "opencda_max_speed",
    "opencda_ignore_traffic_light",
    "opencda_overtake_allowed",
    "opencda_collision_time_ahead",
    "opencda_local_planner_debug",
    "opencda_local_planner_debug_trajectory",
    "opencda_carla_model",
    "opencda_color",
    "sumo_depart",
    "sumo_depart_lane",
    "sumo_depart_pos",
    "sumo_max_speed",
    "sumo_edges",
    "sumo_vtype",
    "sumo_stop",
)
_LIDAR_KEYS = ("x", "y", "z", "rotation", "range", "channels", "rotation_frequency")
_RSU_KEYS = (
    "x",
    "y",
    "z",
    "tx_power",
    "frequency",
    "range",
    "protocol",
    "beacon_interval",
    "scenario",
    "opencda_name",
    "opencda_id",
    "opencda_color",
    "opencda_behavior_services",
)
_RSU_SENSING_KEYS = (
    "perception_activate",
    "detection_range",
    "camera_visualize",
    "camera_num",
    "camera_positions",
    "lidar_visualize",
    "lidar_channels",
    "lidar_range",
    "lidar_points_per_second",
    "lidar_rotation_frequency",
    "lidar_upper_fov",
    "lidar_lower_fov",
    "lidar_dropoff_general_rate",
    "lidar_dropoff_intensity_limit",
    "lidar_dropoff_zero_intensity",
    "lidar_noise_stddev",
    "localization_activate",
    "gnss_noise_alt_stddev",
    "gnss_noise_lat_stddev",
    "gnss_noise_lon_stddev",
)
_PEDESTRIAN_KEYS = (
    "x",
    "y",
    "z",
    "speed",
    "cross_factor",
    "is_invincible",
    "tx_power",
    "frequency",
    "protocol",
    "beacon_interval",
)
_BUILDING_KEYS = ("x", "y", "z", "height", "material")


def upgrade_legacy_group(group: Mapping[str, Any]) -> dict[str, Any] | None:
    """The group in format 2, or None for a group type nothing reads."""
    vehicle = group.get("vehicle")
    upgrade = _UPGRADES.get(vehicle) if isinstance(vehicle, str) else None
    if upgrade is None:
        return None
    items = group.get("path")
    if not isinstance(items, list):
        items = []
    return {
        "vehicle": vehicle,
        "path": [upgrade(item) for item in items if isinstance(item, Mapping)],
    }


def _present(
    item: Mapping[str, Any], keys: tuple[str, ...], prefix: str = ""
) -> dict[str, Any]:
    """The listed keys (stored with `prefix`) that hold a value; null means
    'not set' in format 1."""
    return {
        key: item[prefix + key] for key in keys if item.get(prefix + key) is not None
    }


def _car(item: Mapping[str, Any]) -> dict[str, Any]:
    car = _present(item, _CAR_KEYS)
    color = item.get("color")
    if isinstance(color, int) and not isinstance(color, bool):
        car["color"] = format(color & 0xFFFFFF, "06x")
    rotation = item.get("rotation")
    if isinstance(rotation, (int, float)) and not isinstance(rotation, bool):
        with suppress(OverflowError):
            car["rotation"] = rotation / _LEGACY_DEGREES_PER_RADIAN
    if v2x := _present(item, ("enabled", "communication_range"), "opencda_v2x_"):
        car["opencda_v2x"] = v2x
    car["points"] = [
        _present(point, ("x", "y", "z")) for point in _mappings(item, "points")
    ]
    car["lidars"] = [
        _present(lidar, _LIDAR_KEYS) for lidar in _mappings(item, "lidars")
    ]
    return car


def _mappings(item: Mapping[str, Any], key: str) -> list[Mapping[str, Any]]:
    values = item.get(key)
    if not isinstance(values, list):
        return []
    return [value for value in values if isinstance(value, Mapping)]


def _rsu(item: Mapping[str, Any]) -> dict[str, Any]:
    rsu = _present(item, _RSU_KEYS)
    if item.get("model") == "traffic-light":
        rsu["model"] = "traffic-light"
    if sensing := _present(item, _RSU_SENSING_KEYS, "opencda_"):
        rsu["opencda_sensing"] = sensing
    return rsu


def _pedestrian(item: Mapping[str, Any]) -> dict[str, Any]:
    return _present(item, _PEDESTRIAN_KEYS)


def _building(item: Mapping[str, Any]) -> dict[str, Any]:
    # The editor restores buildings at half scale and without a name.
    return {**_present(item, _BUILDING_KEYS), "scale": 0.5}


_UPGRADES: dict[str, Callable[[Mapping[str, Any]], dict[str, Any]]] = {
    "car": _car,
    "RSU": _rsu,
    "pedestrian": _pedestrian,
    "building": _building,
}
