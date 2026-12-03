from typing import Any

from pydantic import Field, JsonValue, field_validator

from app.scenario_format.base import SafeInt, StrictModel
from app.scenario_format.settings.attacks import normalize_attack
from app.scenario_format.settings.carla import CarlaSettings
from app.scenario_format.settings.opencda import OpenCdaSettings
from app.scenario_format.settings.simulators import (
    ArterySettings,
    CapiSettings,
    MpcSettings,
    OmnetSettings,
    SionnaSettings,
    SumoSettings,
)


class SimulationSettings(StrictModel):
    """Every value the user sets in the editor's simulation settings.

    Mirrors SimulationConfig and its defaults in the frontend
    (scenario-export/model/constants); a missing key takes the default.
    """

    sim_duration: float = 100
    max_ticks: SafeInt | None = Field(default=None, ge=1, le=10000)
    attacks: list[dict[str, JsonValue]] = Field(default_factory=list)
    omnet: OmnetSettings = Field(default_factory=OmnetSettings)
    artery: ArterySettings = Field(default_factory=ArterySettings)
    sumo: SumoSettings = Field(default_factory=SumoSettings)
    sionna: SionnaSettings = Field(default_factory=SionnaSettings)
    carla: CarlaSettings = Field(default_factory=CarlaSettings)
    opencda: OpenCdaSettings = Field(default_factory=OpenCdaSettings)
    capi: CapiSettings = Field(default_factory=CapiSettings)
    mpc: MpcSettings = Field(default_factory=MpcSettings)

    @field_validator("attacks")
    @classmethod
    def _normalize_attacks(cls, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [normalize_attack(attack) for attack in value]


__all__ = ["SimulationSettings"]
