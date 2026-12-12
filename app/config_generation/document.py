from typing import Any

from pydantic import Field

from app.maps.catalog import normalize_carla_map
from app.scenario_format.content import (
    BuildingGroup,
    CarGroup,
    PedestrianGroup,
    RsuGroup,
    ScenarioContent,
)
from app.scenario_format.entities import Building, Car, Pedestrian, Rsu
from app.scenario_format.base import EditorMapOffsets, StrictModel
from app.scenario_format.settings import SimulationSettings


class ScenarioDocument(StrictModel):
    """Everything a generator may read about one saved scenario."""

    cars: tuple[Car, ...] = ()
    rsus: tuple[Rsu, ...] = ()
    pedestrians: tuple[Pedestrian, ...] = ()
    buildings: tuple[Building, ...] = ()
    settings: SimulationSettings = Field(default_factory=SimulationSettings)
    map_offsets: EditorMapOffsets | None = None
    opendrive: str | None = None
    """The saved OpenDRIVE map (up to 40M characters), when a generator asked for it."""

    @property
    def map(self) -> str:
        return self.settings.carla.map

    @classmethod
    def from_content(
        cls, content: ScenarioContent, *, map_name: str | None = None
    ) -> "ScenarioDocument":
        """The stored map column wins over settings.carla.map. Either one is
        checked against the map catalog the way the editor restores a
        scenario, so the map guard cannot be bypassed."""
        settings = content.settings
        carla = settings.carla.model_copy(
            update={"map": normalize_carla_map(map_name or settings.carla.map)}
        )
        settings = settings.model_copy(update={"carla": carla})
        groups = content.scenario_text
        return cls(
            cars=_items(groups, CarGroup),
            rsus=_items(groups, RsuGroup),
            pedestrians=_items(groups, PedestrianGroup),
            buildings=_items(groups, BuildingGroup),
            settings=settings,
            map_offsets=content.map_offsets,
        )


def _items(groups: list[Any], kind: type[Any]) -> tuple[Any, ...]:
    return tuple(
        item for group in groups if isinstance(group, kind) for item in group.path
    )
