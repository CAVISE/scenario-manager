"""Sionna RT scene JSON, ported from the editor's exporters/ui/sionna.ts.

The editor built an object and wrote JSON.stringify(object, null, 2); the
output matches it byte for byte.
"""

from typing import Any

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import (
    ConfigFileSpec,
    ConfigGenerator,
    GeneratedFile,
)
from app.config_generation.text import js_fixed, js_json
from app.scenario_format.entities import Building, Pedestrian, Position, Rsu

FILE_NAME = "sionna_config.json"


class SionnaGenerator(ConfigGenerator):
    key = "sionna"
    title = "Sionna RT"
    files = (ConfigFileSpec("config", "Ray tracing config"),)

    def generate(self, document: ScenarioDocument) -> list[GeneratedFile]:
        json_text = js_json(build_sionna_config(document))
        return [GeneratedFile("config", FILE_NAME, json_text, "application/json")]


def build_sionna_config(document: ScenarioDocument) -> dict[str, Any]:
    sionna = document.settings.sionna
    return {
        "scene": {
            "carrier_frequency": sionna.carrier_frequency,
            "synthetic_array": True,
        },
        "transmitters": [
            *(_rsu(index, rsu) for index, rsu in enumerate(document.rsus)),
            *(
                _pedestrian(index, pedestrian)
                for index, pedestrian in enumerate(document.pedestrians)
            ),
        ],
        "receivers": [
            {"name": f"vehicle_{index}", "position": _position(car)}
            for index, car in enumerate(document.cars)
        ],
        "buildings": [
            _building(index, building)
            for index, building in enumerate(document.buildings)
        ],
        "ray_tracing": {
            "method": "fibonacci",
            "num_samples": sionna.num_samples,
            "max_depth": sionna.max_depth,
            "los": sionna.los,
            "reflection": sionna.reflection,
            "diffraction": sionna.diffraction,
            "scattering": sionna.scattering,
        },
    }


def _position(position: Position) -> list[float]:
    """`+value.toFixed(2)` for each coordinate."""
    return [float(js_fixed(value, 2)) for value in (position.x, position.y, position.z)]


def _rsu(index: int, rsu: Rsu) -> dict[str, Any]:
    return {
        "name": rsu.name or f"rsu_{index}",
        "position": _position(rsu),
        "frequency": rsu.frequency,
        "antenna": {
            "type": rsu.antenna_type,
            "height": rsu.antenna_height,
            "gain": rsu.antenna_gain,
            "polarization": rsu.polarization,
            "orientation": {"azimuth": rsu.azimuth, "tilt": rsu.tilt},
            "array": {
                "rows": rsu.mimo_rows,
                "columns": rsu.mimo_columns,
                "element_spacing": rsu.element_spacing,
            },
        },
    }


def _pedestrian(index: int, pedestrian: Pedestrian) -> dict[str, Any]:
    return {
        "name": f"pedestrian_{index}",
        "position": _position(pedestrian),
        "frequency": pedestrian.frequency,
        "antenna": {
            "type": "isotropic",
            "height": 1.2,
            "gain": 0,
            "polarization": "vertical",
            "orientation": {"azimuth": 0, "tilt": 0},
            "array": {"rows": 1, "columns": 1, "element_spacing": 0.5},
        },
    }


def _building(index: int, building: Building) -> dict[str, Any]:
    return {
        "name": building.name or f"building_{index}",
        "position": _position(building),
        "width": building.width,
        "depth": building.depth,
        "height": building.height,
        "material": building.material,
    }
