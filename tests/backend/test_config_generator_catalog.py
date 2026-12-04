"""What every registered generator promises the API and the editor."""

import pytest

from app.config_generation.catalog import default_generators
from app.config_generation.sumo_networks import built_in_sumo_network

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
    "sumo": [
        ("config", "scenario.sumocfg", "application/xml"),
        ("routes", "scenario.rou.xml", "application/xml"),
        ("polygons", "scenario.poly.xml", "application/xml"),
        ("network", "Town01.net.xml", "application/xml"),
    ],
}


def test_catalog_offers_every_ported_generator():
    assert set(default_generators()) == set(FILES)


@pytest.mark.parametrize("key", sorted(FILES))
def test_generator_returns_its_declared_files(key, scenario_document):
    generator = default_generators()[key]
    document = scenario_document(map_name="Town01")
    if generator.needs_sumo_network:
        network = built_in_sumo_network("Town01")
        document = document.model_copy(update={"sumo_network": network})

    generated = generator.generate(document)

    assert [spec.key for spec in generator.files] == [f.key for f in generated]
    assert [(f.key, f.name, f.media_type) for f in generated] == FILES[key]
