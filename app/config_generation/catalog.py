from collections.abc import Mapping
from functools import cache
from types import MappingProxyType

from app.config_generation.generator import ConfigGenerator
from app.config_generation.generators.artery import ArteryGenerator
from app.config_generation.generators.capi import CapiGenerator
from app.config_generation.generators.carla import CarlaGenerator
from app.config_generation.generators.mpc import MpcGenerator
from app.config_generation.generators.opencda.generator import OpenCdaGenerator
from app.config_generation.generators.sionna import SionnaGenerator
from app.config_generation.generators.sumo.generator import SumoGenerator
from app.config_generation.generators.veins import VeinsGenerator


@cache
def default_generators() -> Mapping[str, ConfigGenerator]:
    """Every generator the API offers, by key; add a simulator here."""
    generators: list[ConfigGenerator] = [
        OpenCdaGenerator(),
        CarlaGenerator(),
        VeinsGenerator(),
        ArteryGenerator(),
        CapiGenerator(),
        MpcGenerator(),
        SionnaGenerator(),
        SumoGenerator(),
    ]
    return MappingProxyType({generator.key: generator for generator in generators})
