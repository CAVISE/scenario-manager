"""What every registered generator promises the API and the editor."""

import pytest

from app.config_generation.catalog import default_generators

# File names are part of the API: the editor downloads them under these names.
FILES = {
    "opencda": [("config", "opencda_config.yaml", "application/yaml")],
    "carla": [("config", "carla_config.yaml", "application/yaml")],
    "veins": [("config", "omnetpp.ini", "text/plain")],
    "artery": [("config", "artery.ini", "text/plain")],
    "capi": [
        ("omnet", "omnet.ini", "text/plain"),
        ("services", "services.xml", "application/xml"),
        ("sensors", "sensors.xml", "application/xml"),
    ],
    "mpc": [("config", "mpc_config.yaml", "application/yaml")],
    "sionna": [("config", "sionna_config.json", "application/json")],
}


def test_catalog_offers_every_ported_generator():
    assert set(default_generators()) == set(FILES)


@pytest.mark.parametrize("key", sorted(FILES))
def test_generator_returns_its_declared_files(key, scenario_document):
    generator = default_generators()[key]

    generated = generator.generate(scenario_document())

    assert [spec.key for spec in generator.files] == [f.key for f in generated]
    assert [(f.key, f.name, f.media_type) for f in generated] == FILES[key]
