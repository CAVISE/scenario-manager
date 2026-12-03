"""Map names the editor offers and the XODR files CARLA needs for them."""

from typing import Any

CARLA_MAPS = (
    "Town01",
    "Town02",
    "Town03",
    "Town04",
    "Town05",
    "Town06",
    "Town07",
    "Town10HD",
    "Town10HD_Opt",
    "TownBig",
    "osm-area.viewer",
    "osm-area-20261021.viewer",
    "osm-area-valid-20261029",
    "osm-area-20261030-certified.viewer",
    "strogino_modified_viewer",
    "strogino-valid-20261029",
    "strogino-smoke-certified.viewer",
)
DEFAULT_CARLA_MAP = "Town03"


def normalize_carla_map(value: Any) -> str:
    """The map name the frontend would keep; unknown names fall back to Town03."""
    if not isinstance(value, str):
        return DEFAULT_CARLA_MAP
    name = value.strip()
    if name == "town10":
        return "Town10HD"
    return name if name in CARLA_MAPS else DEFAULT_CARLA_MAP


# Editor maps whose CARLA map is a different OpenDRIVE file (MAP_ASSET_PROFILES
# in the editor's xodrRepository.ts). The backend does not have those files;
# a run of such a map needs the CARLA OpenDRIVE sent along.
_CARLA_MAP_OF_EDITOR_MAP = {
    "osm-area.viewer": "osm-area",
    "osm-area-20261021.viewer": "osm-area-20261021",
    "osm-area-20261030-certified.viewer": "osm-area-20261030-certified",
    "strogino-smoke-certified.viewer": "strogino-smoke-certified",
    "strogino_modified_viewer": "strogino_modified",
}


def carla_map_name(editor_map: str) -> str:
    """The map name a run uses in CARLA (the editor's getRuntimeXodrName without .xodr)."""
    return _CARLA_MAP_OF_EDITOR_MAP.get(editor_map, editor_map)


def has_own_carla_opendrive(editor_map: str) -> bool:
    """Whether CARLA needs an OpenDRIVE file other than the editor's."""
    return editor_map in _CARLA_MAP_OF_EDITOR_MAP


# Editor → CARLA shift of the standard maps, (x_offs, -y_offs) rounded; used
# when a run has no offsets from the editor.
MAP_OFFSETS = {
    "Town01": (212.003, 123.089),
    "Town02": (97.995, 223.571),
    "Town03": (18.755, -22.391),
    "Town04": (199.921, -169.704),
    "Town05": (-56.835, 3.766),
    "Town06": (122.551, 110.646),
    "Town07": (-74.443, -47.197),
    "Town10HD": (-8.377, 28.583),
}
