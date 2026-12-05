"""The stored scenario blob (Scenario.scenario_text) and its two formats.

`format_version` describes the shape of the objects in the groups:

- missing: format 1, what the editor saves today (flattened `opencda_*`
  fields, angles as floor(radians * 57.32), colours as numbers);
- 2: the editor's own object shape (see entities.py), with the simulation
  settings and the editor map offsets.

Nothing is migrated in the database: format 1 is upgraded when read.
"""

from collections.abc import Mapping
from typing import Annotated, Any, Literal, TypeVar

from pydantic import Field, ValidationError

from app.scenario_format.base import EditorMapOffsets, StrictModel
from app.scenario_format.entities import Building, Car, Pedestrian, Rsu
from app.scenario_format.legacy import LEGACY_UPGRADES
from app.scenario_format.settings import SimulationSettings

ModelT = TypeVar("ModelT", bound=StrictModel)
_CARRIED: dict[str, type[StrictModel]] = {
    "settings": SimulationSettings,
    "map_offsets": EditorMapOffsets,
}
_BLOB_KEYS = frozenset({"format_version", "scenario_text", *_CARRIED})
# Each pass removes every reported error (deepest first), so a few passes
# suffice; the cap only guards against a loop.
_MAX_REPAIRS = 50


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


class ScenarioContent(StrictModel):
    format_version: Literal[2] = 2
    scenario_text: list[ScenarioGroup] = Field(default_factory=list)
    settings: SimulationSettings = Field(default_factory=SimulationSettings)
    map_offsets: EditorMapOffsets | None = None


class OlderFormatError(Exception):
    """A format 1 save onto a scenario already stored in format 2."""


def prepare_scenario_blob(raw: Any, previous: Any = None) -> dict[str, Any]:
    """The blob to store for a save; raises pydantic.ValidationError.

    Format 1 groups are stored as sent. Format 2 is checked strictly; the
    settings and map offsets it leaves out are kept from `previous`, cleaned
    leniently as on read. A format 1 save onto a format 2 scenario raises
    OlderFormatError: it comes from an old editor that misreads angles and
    loses fields.
    """
    blob = _as_blob(raw)
    previous = previous if isinstance(previous, Mapping) else {}
    if "format_version" not in blob:
        if "format_version" in previous:
            raise OlderFormatError(
                "This scenario was saved by a newer editor; reload the page"
            )
        return {"scenario_text": blob.get("scenario_text", [])}
    stored = ScenarioContent.model_validate(blob).model_dump(
        mode="json", exclude_none=True
    )
    for key, model in _CARRIED.items():
        if key not in blob and (kept := _validate_leniently(model, previous.get(key))):
            stored[key] = kept.model_dump(mode="json", exclude_none=True)
    return stored


def read_scenario_content(blob: Any) -> ScenarioContent:
    """Parse a stored blob in either format; never raises.

    Invalid values fall back to their defaults and objects without a valid
    position are skipped, so an old or damaged scenario still opens. In
    format 1 only the first group of each type counts, as in the editor.
    """
    blob = _as_blob(blob)
    legacy = "format_version" not in blob
    groups = blob.get("scenario_text")
    parsed: list[Any] = []
    seen: set[str] = set()
    for group in groups if isinstance(groups, list) else []:
        vehicle = group.get("vehicle") if isinstance(group, Mapping) else None
        if not isinstance(vehicle, str) or vehicle not in _GROUPS:
            continue
        if legacy and vehicle in seen:
            continue
        seen.add(vehicle)
        group_model, item_model = _GROUPS[vehicle]
        items = group.get("path")
        items = items if isinstance(items, list) else []
        if legacy:
            upgrade = LEGACY_UPGRADES[vehicle]
            items = [upgrade(item) for item in items if isinstance(item, Mapping)]
        path = [
            item
            for raw_item in items
            if (item := _validate_leniently(item_model, raw_item)) is not None
        ]
        parsed.append(group_model.model_construct(vehicle=vehicle, path=path))
    return ScenarioContent.model_construct(
        scenario_text=parsed,
        settings=_validate_leniently(SimulationSettings, blob.get("settings"))
        or SimulationSettings(),
        map_offsets=_validate_leniently(EditorMapOffsets, blob.get("map_offsets")),
    )


def _as_blob(raw: Any) -> Mapping[str, Any]:
    """The {"scenario_text": [...]} wrapper the routers have always stored."""
    if isinstance(raw, list):
        return {"scenario_text": raw}
    if isinstance(raw, Mapping):
        return raw if _BLOB_KEYS & raw.keys() else {"scenario_text": [raw]}
    return {}


def _validate_leniently(model: type[ModelT], data: Any) -> ModelT | None:
    """Validate, dropping each invalid value so its default applies.

    Stored scenarios may hold values a newer release rejects, and reading
    must not fail on them. Returns None when a required value is missing or
    invalid.
    """
    data = _mutable_copy(data)
    for _ in range(_MAX_REPAIRS):
        try:
            return model.model_validate(data)
        except ValidationError as exc:
            paths = [_existing_path(data, error["loc"]) for error in exc.errors()]
            if not all(paths):
                return None
            # Deepest and highest list indexes first, so no index shifts.
            for path in sorted(set(paths), reverse=True):
                _delete(data, path)
    return None


def _mutable_copy(data: Any) -> Any:
    if isinstance(data, Mapping):
        return {key: _mutable_copy(value) for key, value in data.items()}
    if isinstance(data, (list, tuple)):
        return [_mutable_copy(item) for item in data]
    return data


def _existing_path(data: Any, loc: tuple[Any, ...]) -> tuple[Any, ...]:
    """The part of `loc` that exists in `data`; empty when nothing does
    (a missing required value, or data that is not a mapping at all)."""
    path: list[Any] = []
    current = data
    for part in loc:
        if (isinstance(current, dict) and part in current) or (
            isinstance(current, list) and isinstance(part, int) and part < len(current)
        ):
            path.append(part)
            current = current[part]
        # Other parts are union tags or validator names; skip them.
    return tuple(path)


def _delete(data: Any, path: tuple[Any, ...]) -> None:
    parent = data
    for part in path[:-1]:
        parent = parent[part]
    del parent[path[-1]]
