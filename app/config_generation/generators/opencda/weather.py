"""CARLA weather presets as OpenCDA world.weather values (opencdaWeather.ts)."""

from collections.abc import Mapping

_CLEAR_NOON = {
    "sun_altitude_angle": 75,
    "cloudiness": 0,
    "precipitation": 0,
    "precipitation_deposits": 0,
    "wind_intensity": 0,
    "fog_density": 0,
    "fog_distance": 0,
    "fog_falloff": 0,
    "wetness": 0,
}


def _preset(**changes: float) -> dict[str, float]:
    return {**_CLEAR_NOON, **changes}


WEATHER_PRESETS: Mapping[str, Mapping[str, float]] = {
    "ClearNoon": _CLEAR_NOON,
    "CloudyNoon": _preset(sun_altitude_angle=60, cloudiness=70),
    "WetNoon": _preset(
        sun_altitude_angle=60, cloudiness=80, precipitation=30, wetness=40
    ),
    "WetCloudyNoon": _preset(
        sun_altitude_angle=45, cloudiness=90, precipitation=50, wetness=60
    ),
    "SoftRainNoon": _preset(
        sun_altitude_angle=45, cloudiness=90, precipitation=25, wetness=50
    ),
    "MidRainyNoon": _preset(
        sun_altitude_angle=30, cloudiness=95, precipitation=60, wetness=80
    ),
    "HardRainNoon": _preset(
        sun_altitude_angle=20, cloudiness=100, precipitation=90, wetness=100
    ),
    "ClearSunset": _preset(sun_altitude_angle=15, cloudiness=10),
    "CloudySunset": _preset(sun_altitude_angle=10, cloudiness=70),
    "WetSunset": _preset(
        sun_altitude_angle=8, cloudiness=85, precipitation=30, wetness=50
    ),
    "WetCloudySunset": _preset(
        sun_altitude_angle=5, cloudiness=95, precipitation=45, wetness=70
    ),
    "SoftRainSunset": _preset(
        sun_altitude_angle=5, cloudiness=90, precipitation=35, wetness=60
    ),
    "MidRainSunset": _preset(
        sun_altitude_angle=0, cloudiness=100, precipitation=65, wetness=85
    ),
    "HardRainSunset": _preset(
        sun_altitude_angle=-5, cloudiness=100, precipitation=95, wetness=100
    ),
}


def weather_values(preset: str, override: Mapping[str, float]) -> dict[str, float]:
    """Preset values with the user's overrides; a new override key goes last."""
    return {**WEATHER_PRESETS.get(preset, _CLEAR_NOON), **override}
