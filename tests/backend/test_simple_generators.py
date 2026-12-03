"""The CARLA, Veins, Artery, CAPI, MPC and Sionna generators against the editor.

The goldens in fixtures/config_generation/golden were printed by the editor's
TypeScript generators for the scenarios in golden/sample.json and
golden/custom.json; the harness inputs are in golden/README.golden.ts.txt.
"""

import configparser
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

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
from app.scenario_format.content import read_scenario_content

GOLDEN = Path(__file__).parent / "fixtures" / "config_generation" / "golden"
SETTINGS_ONLY = {
    "empty": {},
    "no_extra_configs": {"capi": {"extra_configs": []}},
    "no_services": {
        "capi": {"ca_service_enabled": False, "cosim_service_enabled": False}
    },
}
ORIGIN = {"x": 0, "y": 0, "z": 0}


def _blob(scenario: str) -> dict:
    if scenario in SETTINGS_ONLY:
        return {"format_version": 2, "settings": SETTINGS_ONLY[scenario]}
    return json.loads((GOLDEN / f"{scenario}.json").read_text())


def _document(blob: dict) -> ScenarioDocument:
    return ScenarioDocument.from_content(read_scenario_content(blob))


def _scenario(
    *, cars: tuple[dict, ...] = (), rsus: tuple[dict, ...] = (), **settings
) -> ScenarioDocument:
    groups = [
        {"vehicle": "car", "path": list(cars)},
        {"vehicle": "RSU", "path": list(rsus)},
    ]
    return _document(
        {"format_version": 2, "scenario_text": groups, "settings": settings}
    )


def _render(
    generator: ConfigGenerator, document: ScenarioDocument, key: str = "config"
) -> str:
    (generated,) = [f for f in generator.generate(document) if f.key == key]
    return generated.content


def _ini(text: str) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, delimiters=("=",))
    parser.optionxform = str  # type: ignore[assignment, method-assign]
    parser.read_string(text)
    return parser


def _parse(name: str, text: str) -> Any:
    parsers = {
        ".yaml": yaml.safe_load,
        ".json": json.loads,
        ".xml": ET.fromstring,
        ".ini": _ini,
    }
    return parsers[Path(name).suffix](text)


def _golden(generator: ConfigGenerator, key: str, scenario: str, golden: str):
    return pytest.param(generator, key, scenario, golden, id=golden)


GOLDENS = [
    _golden(CarlaGenerator(), "config", "empty", "default_empty.carla.yaml"),
    _golden(CarlaGenerator(), "config", "sample", "sample.carla.yaml"),
    _golden(CarlaGenerator(), "config", "custom", "custom.carla.yaml"),
    _golden(VeinsGenerator(), "config", "empty", "default_empty.omnetpp.ini"),
    _golden(VeinsGenerator(), "config", "sample", "sample.omnetpp.ini"),
    _golden(VeinsGenerator(), "config", "custom", "custom.omnetpp.ini"),
    _golden(ArteryGenerator(), "config", "empty", "default_empty.artery.ini"),
    _golden(ArteryGenerator(), "config", "sample", "sample.artery.ini"),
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
    _golden(SionnaGenerator(), "config", "sample", "sample.sionna_config.json"),
    _golden(SionnaGenerator(), "config", "custom", "custom.sionna_config.json"),
]


@pytest.mark.parametrize(("generator", "key", "scenario", "golden"), GOLDENS)
def test_matches_the_editor_output(generator, key, scenario, golden):
    content = _render(generator, _document(_blob(scenario)), key)

    assert content == (GOLDEN / golden).read_text()
    assert _parse(golden, content) is not None


# CARLA


def _carla(document: ScenarioDocument) -> dict:
    return yaml.safe_load(_render(CarlaGenerator(), document))


def test_carla_rsu_name_is_escaped():
    name = 'RSU "A" \\ east'
    document = _scenario(rsus=({**ORIGIN, "name": name},))

    assert _carla(document)["scenario"]["rsu_list"][0]["name"] == name


def test_carla_car_model_is_quoted_when_yaml_would_misread_it():
    document = _scenario(
        cars=({**ORIGIN, "model": "a: b"}, {**ORIGIN, "model": "true"})
    )

    cavs = _carla(document)["scenario"]["single_cav_list"]

    assert [cav["model"] for cav in cavs] == ["a: b", "true"]


def test_carla_exponent_numbers_stay_numbers():
    document = _scenario(carla={"fixed_delta_seconds": 1e-7})

    assert _carla(document)["world"]["fixed_delta_seconds"] == pytest.approx(1e-7)


def test_carla_every_editor_map_is_a_plain_yaml_scalar():
    for map_name in CARLA_MAPS:
        document = _scenario(carla={"map": map_name})

        assert _carla(document)["world"]["town"] == map_name


def test_carla_town_comes_from_the_map_column():
    content = read_scenario_content(
        {"format_version": 2, "settings": {"carla": {"map": "Town01"}}}
    )
    document = ScenarioDocument.from_content(content, map_name="Town05")

    assert _carla(document)["world"]["town"] == "Town05"


def test_carla_car_without_route_has_no_destination():
    cav = _carla(_scenario(cars=(ORIGIN,)))["scenario"]["single_cav_list"][0]

    assert "destination" not in cav


def test_carla_sensor_header_stays_when_every_sensor_is_off():
    off = dict.fromkeys(("camera", "lidar", "radar", "gnss", "imu"), False)

    yaml_text = _render(CarlaGenerator(), _scenario(carla={"sensors": off}))

    assert yaml_text.endswith("\nscenario:\nsensor:")


# Veins


def test_veins_dsrc_uses_the_its_g5_channel_settings():
    # The editor merged the settings before exporting, which turns DSRC into ITS-G5.
    ini = _render(VeinsGenerator(), _scenario(omnet={"protocol": "DSRC"}))

    assert "*.node[*].nic.mac1609_4.useServiceChannel = false" in ini


# Artery


def test_artery_quoted_strings_are_escaped():
    document = _scenario(
        rsus=(ORIGIN,),
        artery={"sumo_config": r'C:\runs\my "best".sumocfg', "datetime": 'a "b"'},
    )

    ini = _render(ArteryGenerator(), document)

    assert r'*.traci.launcher.sumocfg = "C:\\runs\\my \"best\".sumocfg"' in ini
    assert r'*.node[*].middleware.datetime = "a \"b\""' in ini
    assert r'*.rsu[0].middleware.datetime = "a \"b\""' in ini


def _artery_services(ini: str, node: str) -> list[str]:
    line = next(
        line
        for line in ini.splitlines()
        if line.startswith(f"{node}.middleware.services")
    )
    return re.findall(r'type=\\"([\w.]+)\\"', line)


def test_artery_vehicles_get_every_enabled_service():
    document = _scenario(artery={"denm_enabled": True, "cp_service_enabled": True})

    services = _artery_services(_render(ArteryGenerator(), document), "*.node[*]")

    assert services == [
        "artery.application.CaService",
        "artery.application.DenmService",
        "artery.cp.CpService",
    ]


def test_artery_rsu_without_services_gets_an_empty_list():
    document = _scenario(
        rsus=(ORIGIN,),
        artery={"rsu_cam_enabled": False, "rsu_denm_enabled": False},
    )

    ini = _render(ArteryGenerator(), document)

    assert '*.rsu[0].middleware.services = xml("<services></services>")' in ini


# CAPI


def test_capi_quoted_strings_are_escaped():
    extra = {
        "name": "two_ray",
        "path_loss_type": 'Two"Ray',
        "small_scale_variations": False,
        "visualization": False,
    }
    document = _scenario(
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


def test_capi_filter_pattern_is_escaped_in_xml():
    pattern = '<cav|rsu> & "x"'
    document = _scenario(capi={"cosim_filter_pattern": pattern})

    root = ET.fromstring(_render(CapiGenerator(), document, "services"))
    name = root.find("service/filters/name")

    assert name is not None
    assert name.get("pattern") == pattern


def test_capi_services_without_cosim_list_only_the_ca_service():
    document = _scenario(capi={"cosim_service_enabled": False, "ca_service_port": 4001})

    root = ET.fromstring(_render(CapiGenerator(), document, "services"))

    listener = root.find("service/listener")

    assert [service.get("type") for service in root] == ["artery.application.CaService"]
    assert listener is not None
    assert listener.get("port") == "4001"


# MPC


def test_mpc_exponent_numbers_stay_numbers():
    document = _scenario(mpc={"dt": 1e-7, "Qf": [1e-7, 0, 0, 1e21]})

    config = yaml.safe_load(_render(MpcGenerator(), document))

    assert config["dt"] == pytest.approx(1e-7)
    assert config["Qf"] == pytest.approx([1e-7, 0, 0, 1e21])


# Sionna


def test_sionna_names_with_quotes_stay_valid_json():
    blob = {
        "format_version": 2,
        "scenario_text": [
            {"vehicle": "RSU", "path": [{**ORIGIN, "name": 'RSU "A"'}]},
            {"vehicle": "building", "path": [{**ORIGIN, "name": 'B\\"1'}]},
        ],
    }

    config = json.loads(_render(SionnaGenerator(), _document(blob)))

    assert config["transmitters"][0]["name"] == 'RSU "A"'
    assert config["buildings"][0]["name"] == 'B\\"1'
