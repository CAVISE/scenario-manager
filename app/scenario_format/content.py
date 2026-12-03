"""The stored scenario blob (Scenario.scenario_text) and its two formats.

`format_version` describes the shape of the objects in the groups:

- missing: format 1, what the editor saves today (flattened `opencda_*`
  fields, angles as floor(radians * 57.32), colours as numbers);
- 2: the editor's own object shape (see entities.py).

`settings` and `map_offsets` may accompany either format. Nothing is migrated
in the database: format 1 is upgraded when read.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, Any, Literal

from pydantic import Field

from app.scenario_format.entities import Building, Car, Pedestrian, Rsu
from app.scenario_format.legacy import upgrade_legacy_group
from app.scenario_format.lenient import strip_unknown_keys, validate_leniently
from app.scenario_format.base import StrictModel
from app.scenario_format.settings import SimulationSettings

CONTENT_FORMAT: Literal[2] = 2
_CARRIED_KEYS = ("settings", "map_offsets")
_BLOB_KEYS = frozenset({"format_version", "scenario_text", *_CARRIED_KEYS})


class CarGroup(StrictModel):
    vehicle: Literal["car"]
    path: list[Car] = Field(default_factory=list)


class RsuGroup(StrictModel):
    vehicle: Literal["RSU"]
    path: list[Rsu] = Field(default_factory=list)


class PedestrianGroup(StrictModel):
    vehicle: Literal["pedestrian"]
    path: list[Pedestrian] = Field(default_factory=list)


class BuildingGroup(StrictModel):
    vehicle: Literal["building"]
    path: list[Building] = Field(default_factory=list)


ScenarioGroup = Annotated[
    CarGroup | RsuGroup | PedestrianGroup | BuildingGroup,
    Field(discriminator="vehicle"),
]
_GROUPS: dict[str, tuple[type[StrictModel], type[StrictModel]]] = {
    "car": (CarGroup, Car),
    "RSU": (RsuGroup, Rsu),
    "pedestrian": (PedestrianGroup, Pedestrian),
    "building": (BuildingGroup, Building),
}


class EditorMapOffsets(StrictModel):
    """libOpenDRIVE's x_offs/y_offs of the editor map (editor = OpenDRIVE - offset)."""

    x: float
    y: float


class ScenarioContent(StrictModel):
    format_version: Literal[2] = CONTENT_FORMAT
    scenario_text: list[ScenarioGroup] = Field(default_factory=list)
    settings: SimulationSettings = Field(default_factory=SimulationSettings)
    map_offsets: EditorMapOffsets | None = None


@dataclass(frozen=True)
class PreparedBlob:
    blob: dict[str, Any]
    warning: str | None = None


def prepare_scenario_blob(raw: Any, previous: Any = None) -> PreparedBlob:
    """The blob to store for a save; raises pydantic.ValidationError.

    What the client sent is checked strictly (format 1 groups excepted, they
    are stored as sent) after unknown keys are dropped with a warning. Settings
    and map offsets the save leaves out are kept from `previous`, so an old
    editor tab does not wipe them; those are cleaned leniently, as on read.
    """
    blob = dict(_as_blob(raw))
    if _has_format_version(blob):
        blob, dropped = strip_unknown_keys(ScenarioContent, blob)
        stored = ScenarioContent.model_validate(blob).model_dump(
            mode="json", exclude_none=True
        )
    else:
        sent = {key: blob[key] for key in _CARRIED_KEYS if key in blob}
        sent, dropped = strip_unknown_keys(ScenarioContent, sent)
        checked = ScenarioContent.model_validate(sent).model_dump(
            mode="json", exclude_none=True, include=set(sent)
        )
        stored = {**blob, **checked}
    if isinstance(previous, Mapping):
        for key in _CARRIED_KEYS:
            if key not in blob and (kept := _carried(key, previous.get(key))):
                stored[key] = kept
    warning = f"Ignored unknown fields: {', '.join(dropped)}" if dropped else None
    return PreparedBlob(stored, warning)


def read_scenario_content(blob: Any) -> ScenarioContent:
    """Parse a stored blob in either format; never raises.

    Invalid values fall back to their defaults and objects without a valid
    position are skipped, so an old or damaged scenario still opens. In
    format 1 only the first group of each type counts, as in the editor.
    """
    blob = _as_blob(blob)
    current = _has_format_version(blob)
    groups = blob.get("scenario_text")
    parsed: list[Any] = []
    seen: set[str] = set()
    for group in groups if isinstance(groups, list) else []:
        if not isinstance(group, Mapping):
            continue
        upgraded = group if current else upgrade_legacy_group(group)
        vehicle = upgraded.get("vehicle") if upgraded else None
        if not isinstance(vehicle, str) or vehicle not in _GROUPS:
            continue
        if not current and vehicle in seen:
            continue
        seen.add(vehicle)
        group_model, item_model = _GROUPS[vehicle]
        items = upgraded.get("path") if upgraded else None
        path = [
            item
            for raw_item in (items if isinstance(items, list) else [])
            if (item := validate_leniently(item_model, raw_item)) is not None
        ]
        parsed.append(group_model.model_construct(vehicle=vehicle, path=path))
    return ScenarioContent.model_construct(
        format_version=CONTENT_FORMAT,
        scenario_text=parsed,
        settings=read_scenario_settings(blob),
        map_offsets=validate_leniently(EditorMapOffsets, blob.get("map_offsets")),
    )


def read_scenario_settings(blob: Any) -> SimulationSettings:
    """The settings of a stored blob, defaults where missing or invalid."""
    return _lenient_settings(_as_blob(blob).get("settings")) or SimulationSettings()


def _lenient_settings(value: Any) -> SimulationSettings | None:
    if not isinstance(value, Mapping):
        return None
    attacks = value.get("attacks")
    if isinstance(attacks, list):
        # One invalid attack must not take the others with it.
        value = {**value, "attacks": [a for a in attacks if _valid_attack(a)]}
    return validate_leniently(SimulationSettings, value)


def _valid_attack(attack: Any) -> bool:
    try:
        SimulationSettings.model_validate({"attacks": [attack]})
    except ValueError:
        return False
    return True


def _carried(key: str, value: Any) -> dict[str, Any] | None:
    model: StrictModel | None = (
        _lenient_settings(value)
        if key == "settings"
        else validate_leniently(EditorMapOffsets, value)
    )
    return model.model_dump(mode="json", exclude_none=True) if model else None


def _has_format_version(blob: Mapping[str, Any]) -> bool:
    return "format_version" in blob


def _as_blob(raw: Any) -> Mapping[str, Any]:
    """The {"scenario_text": [...]} wrapper the routers have always stored."""
    if isinstance(raw, list):
        return {"scenario_text": raw}
    if isinstance(raw, Mapping):
        return raw if _BLOB_KEYS & raw.keys() else {"scenario_text": [raw]}
    return {}
