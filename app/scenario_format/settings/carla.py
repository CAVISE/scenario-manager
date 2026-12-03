from typing import Any, Literal

from pydantic import Field, field_validator

from app.scenario_format.base import Port, SafeInt, SingleLine, StrictModel
from app.maps.catalog import DEFAULT_CARLA_MAP, normalize_carla_map

WeatherPreset = Literal[
    "ClearNoon",
    "CloudyNoon",
    "WetNoon",
    "WetCloudyNoon",
    "SoftRainNoon",
    "MidRainyNoon",
    "HardRainNoon",
    "ClearSunset",
    "CloudySunset",
    "WetSunset",
    "WetCloudySunset",
    "SoftRainSunset",
    "MidRainSunset",
    "HardRainSunset",
]


class CarlaSensors(StrictModel):
    camera: bool = True
    lidar: bool = True
    radar: bool = False
    gnss: bool = True
    imu: bool = True


class CarlaSettings(StrictModel):
    map: SingleLine = DEFAULT_CARLA_MAP
    weather_preset: WeatherPreset = "ClearNoon"
    weather_override: dict[SingleLine, float] = Field(default_factory=dict)
    client_port: Port = 2000
    seed: SafeInt = 42
    num_vehicles: SafeInt = 50
    num_pedestrians: SafeInt = 20
    fixed_delta_seconds: float = 0.05
    traffic_manager_port: Port = 8001
    synchronous_mode: bool = True
    sensors: CarlaSensors = Field(default_factory=CarlaSensors)
    lidar_channels: SafeInt = 32
    lidar_range: float = 50
    camera_fov: float = 90

    @field_validator("map", mode="before")
    @classmethod
    def _normalize_map(cls, value: Any) -> str:
        return normalize_carla_map(value)
