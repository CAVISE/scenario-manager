"""Helpers shared by the generators for writing config files."""

import math
from typing import Any

import yaml

from app.config_generation.generator import GenerationError
from app.scenario_format.entities import Position


class NumberOutOfRangeError(GenerationError):
    """A computed number is infinite or NaN."""

    def __init__(self, value: float):
        super().__init__(
            f"{value} is out of range", code="generation.number_out_of_range"
        )


class _Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data: Any) -> bool:
        return True  # write a repeated list out again, not as an &id001 alias


def _finite_float(dumper: _Dumper, value: float) -> yaml.Node:
    if not math.isfinite(value):
        raise NumberOutOfRangeError(value)
    return dumper.represent_float(value)


def _sequence(dumper: _Dumper, value: list | tuple) -> yaml.Node:
    """Lists of plain values on one line, like coordinates: [1.0, 2.0, 0.0]."""
    flat = not any(isinstance(item, (list, tuple, dict)) for item in value)
    return dumper.represent_sequence("tag:yaml.org,2002:seq", value, flow_style=flat)


def _string(dumper: _Dumper, value: str) -> yaml.Node:
    # PyYAML would write NEL raw between single quotes, where it reads back as
    # a space; between double quotes it is escaped.
    style = '"' if "\x85" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_Dumper.add_representer(float, _finite_float)
_Dumper.add_representer(str, _string)
_Dumper.add_representer(list, _sequence)
_Dumper.add_representer(tuple, _sequence)


def to_yaml(data: Any) -> str:
    return yaml.dump(data, Dumper=_Dumper, sort_keys=False, allow_unicode=True)


def position_xyz(position: Position) -> list[float]:
    return [round(position.x, 2), round(position.y, 2), round(position.z, 2)]


def omnet_string(value: str) -> str:
    """A quoted OMNeT++ ini string."""
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'
