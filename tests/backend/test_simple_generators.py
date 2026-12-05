"""The CARLA, Veins, Artery, CAPI, MPC and Sionna generators against the editor.

The goldens in fixtures/config_generation/golden were printed by the editor's
TypeScript generators for default settings and for the scenario in
golden/custom.json; the harness inputs are in golden/README.golden.ts.txt.
"""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml  # type: ignore[import-untyped]  # no types-PyYAML in dev deps

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import ConfigGenerator
from app.config_generation.generators.artery import ArteryGenerator
from app.config_generation.generators.capi import CapiGenerator
from app.config_generation.generators.carla import CarlaGenerator
from app.config_generation.generators.mpc import MpcGenerator
from app.config_generation.generators.sionna import SionnaGenerator
from app.config_generation.generators.veins import VeinsGenerator
from app.maps.catalog import CARLA_MAPS

GOLDEN = Path(__file__).parent / "fixtures" / "config_generation" / "golden"
SETTINGS_ONLY = {
    "empty": {},
    "no_extra_configs": {"capi": {"extra_configs": []}},
    "no_services": {
        "capi": {"ca_service_enabled": False, "cosim_service_enabled": False}
    },
}
ORIGIN = {"x": 0, "y": 0, "z": 0}


def _group(vehicle: str, *items: dict) -> dict:
    return {"vehicle": vehicle, "path": [{**ORIGIN, **item} for item in items]}


def _render(
    generator: ConfigGenerator, document: ScenarioDocument, key: str = "config"
) -> str:
    (generated,) = [f for f in generator.generate(document) if f.key == key]
    return generated.content


def _golden(generator: ConfigGenerator, key: str, scenario: str, golden: str):
    return pytest.param(generator, key, scenario, golden, id=golden)


GOLDENS = [
    _golden(CarlaGenerator(), "config", "empty", "default_empty.carla.yaml"),
    _golden(CarlaGenerator(), "config", "custom", "custom.carla.yaml"),
    _golden(VeinsGenerator(), "config", "empty", "default_empty.omnetpp.ini"),
    _golden(VeinsGenerator(), "config", "custom", "custom.omnetpp.ini"),
    _golden(ArteryGenerator(), "config", "empty", "default_empty.artery.ini"),
    _golden(ArteryGenerator(), "config", "custom", "custom.artery.ini"),
    _golden(CapiGenerator(), "omnet", "empty", "default.capi.omnet.ini"),
    _golden(CapiGenerator(), "omnet", "no_extra_configs", "noextra.capi.omnet.ini"),
    _golden(CapiGenerator(), "omnet", "custom", "custom.capi.omnet.ini"),
    _golden(CapiGenerator(), "services", "empty", "default.services.xml"),
    _golden(CapiGenerator(), "services", "no_services", "none.services.xml"),
    _golden(CapiGenerator(), "services", "custom", "custom.services.xml"),
    _golden(CapiGenerator(), "sensors", "empty", "sensors.xml"),
    _golden(MpcGenerator(), "config", "empty", "default.mpc_config.yaml"),
    _golden(MpcGenerator(), "config", "custom", "custom.mpc_config.yaml"),
    _golden(SionnaGenerator(), "config", "empty", "default_empty.sionna_config.json"),
    _golden(SionnaGenerator(), "config", "custom", "custom.sionna_config.json"),
]


@pytest.mark.parametrize(("generator", "key", "scenario", "golden"), GOLDENS)
def test_matches_the_editor_output(scenario_document, generator, key, scenario, golden):
    if scenario in SETTINGS_ONLY:
        document = scenario_document(**SETTINGS_ONLY[scenario])
    else:
        blob = json.loads((GOLDEN / f"{scenario}.json").read_text())
        document = scenario_document(*blob["scenario_text"], **blob["settings"])

    assert _render(generator, document, key) == (GOLDEN / golden).read_text()


# CARLA


def _carla(document: ScenarioDocument) -> dict:
    return yaml.safe_load(_render(CarlaGenerator(), document))


def test_carla_rsu_name_is_escaped(scenario_document):
    name = 'RSU "A" \\ east'
    document = scenario_document(_group("RSU", {"name": name}))

    assert _carla(document)["scenario"]["rsu_list"][0]["name"] == name


def test_carla_every_editor_map_is_a_plain_yaml_scalar(scenario_document):
    for map_name in CARLA_MAPS:
        document = scenario_document(carla={"map": map_name})

        assert _carla(document)["world"]["town"] == map_name


def test_carla_car_without_route_has_no_destination(scenario_document):
    document = scenario_document(_group("car", {}))

    cav = _carla(document)["scenario"]["single_cav_list"][0]

    assert "destination" not in cav


def test_carla_sensor_header_stays_when_every_sensor_is_off(scenario_document):
    off = dict.fromkeys(("camera", "lidar", "radar", "gnss", "imu"), False)

    yaml_text = _render(CarlaGenerator(), scenario_document(carla={"sensors": off}))

    assert yaml_text.endswith("\nscenario:\nsensor:")


# Artery


def test_artery_quoted_strings_are_escaped(scenario_document):
    document = scenario_document(
        _group("RSU", {}),
        artery={"sumo_config": r'C:\runs\my "best".sumocfg', "datetime": 'a "b"'},
    )

    ini = _render(ArteryGenerator(), document)

    assert r'*.traci.launcher.sumocfg = "C:\\runs\\my \"best\".sumocfg"' in ini
    assert r'*.node[*].middleware.datetime = "a \"b\""' in ini
    assert r'*.rsu[0].middleware.datetime = "a \"b\""' in ini


def test_artery_rsu_without_services_gets_an_empty_list(scenario_document):
    document = scenario_document(
        _group("RSU", {}),
        artery={"rsu_cam_enabled": False, "rsu_denm_enabled": False},
    )

    ini = _render(ArteryGenerator(), document)

    assert '*.rsu[0].middleware.services = xml("<services></services>")' in ini


# CAPI


def test_capi_quoted_strings_are_escaped(scenario_document):
    extra = {
        "name": "two_ray",
        "path_loss_type": 'Two"Ray',
        "small_scale_variations": False,
        "visualization": False,
    }
    document = scenario_document(
        capi={
            "address": 'tcp://"x"',
            "traci_hostname": r"host\1",
            "cmdenv_output_file": 'log "1"',
            "datetime": 'd"t',
            "extra_configs": [extra],
        }
    )

    ini = _render(CapiGenerator(), document, "omnet")

    assert r'*.capi.address = "tcp://\"x\""' in ini
    assert r'*.traci.launcher.hostname = "host\\1"' in ini
    assert r'cmdenv-output-file = "log \"1\""' in ini
    assert r'*.node[*].middleware.datetime = "d\"t"' in ini
    assert r'*.radioMedium.pathLossType = "Two\"Ray"' in ini


def test_capi_filter_pattern_is_escaped_in_xml(scenario_document):
    pattern = '<cav|rsu> & "x"'
    document = scenario_document(capi={"cosim_filter_pattern": pattern})

    root = ET.fromstring(_render(CapiGenerator(), document, "services"))
    name = root.find("service/filters/name")

    assert name is not None
    assert name.get("pattern") == pattern


# Sionna


def test_sionna_names_with_quotes_stay_valid_json(scenario_document):
    document = scenario_document(
        _group("RSU", {"name": 'RSU "A"'}),
        _group("building", {"name": 'B\\"1'}),
    )

    config = json.loads(_render(SionnaGenerator(), document))

    assert config["transmitters"][0]["name"] == 'RSU "A"'
    assert config["buildings"][0]["name"] == 'B\\"1'
