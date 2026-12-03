"""The backend OpenCDA generator against the editor's TypeScript output.

The *.yaml goldens were produced by running the editor's opencda.ts on the
matching *.json scenario (see fixtures/config_generation/README.md).
"""

import json
from pathlib import Path

import pytest
import yaml

from app.scenario_format.content import read_scenario_content
from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import GenerationError
from app.config_generation.generators.opencda.generator import (
    render_opencda_yaml,
)
from app.config_generation.text import NumberOutOfRangeError
from app.opencda_config import parse_open_cda_yaml

FIXTURES = Path(__file__).parent / "fixtures" / "config_generation" / "opencda"
CONTRACT = (
    Path(__file__).parents[2]
    / "contracts"
    / "opencda"
    / "representative-runtime-config.yaml"
)


def _document(blob: dict) -> ScenarioDocument:
    return ScenarioDocument.from_content(read_scenario_content(blob))


def _scenario(*cars: dict, rsus: tuple[dict, ...] = (), **settings) -> ScenarioDocument:
    groups = [
        {"vehicle": "car", "path": list(cars)},
        {"vehicle": "RSU", "path": list(rsus)},
    ]
    return _document(
        {"format_version": 2, "scenario_text": groups, "settings": settings}
    )


def _cav(document: ScenarioDocument) -> dict:
    return yaml.safe_load(render_opencda_yaml(document))["scenario"]["single_cav_list"][
        0
    ]


@pytest.mark.parametrize("case", ["full", "aim_check", "empty"])
def test_matches_the_editor_output(case):
    blob = json.loads((FIXTURES / f"{case}.json").read_text())

    assert (
        render_opencda_yaml(_document(blob)) == (FIXTURES / f"{case}.yaml").read_text()
    )


def test_matches_the_runtime_contract():
    document = _scenario(
        {"x": 1.005, "y": 2.004, "z": 0, "points": [{"x": 10, "y": 20, "z": 0}]},
        rsus=({"x": 1, "y": 2, "z": 3, "range": 300, "beacon_interval": 100},),
    )

    assert render_opencda_yaml(document) == CONTRACT.read_text().rstrip("\n")


@pytest.mark.parametrize("case", ["full", "aim_check", "empty"])
def test_output_passes_the_runtime_validation(case):
    blob = json.loads((FIXTURES / f"{case}.json").read_text())

    parse_open_cda_yaml(render_opencda_yaml(_document(blob)))


def test_cav_id_falls_back_to_the_position_in_the_list():
    document = _scenario(
        {"x": 0, "y": 0, "z": 0, "id": "7abc"}, {"x": 1, "y": 1, "z": 0}
    )

    cavs = yaml.safe_load(render_opencda_yaml(document))["scenario"]["single_cav_list"]

    assert [cav["id"] for cav in cavs] == [100, 200]


def test_empty_sensing_override_keeps_the_vehicle_base_sensing():
    document = _scenario({"x": 0, "y": 0, "z": 0, "opencda_sensing": {}})

    assert "sensing" not in _cav(document)


def test_tiny_numbers_stay_numbers_in_yaml():
    document = _scenario(opencda={"gnss_noise": {"lat_stddev": 1e-7}})

    config = yaml.safe_load(render_opencda_yaml(document))
    gnss = config["vehicle_base"]["sensing"]["localization"]["gnss"]

    assert gnss["noise_lat_stddev"] == pytest.approx(1e-7)


def test_unsafe_strings_are_quoted():
    document = _scenario(
        {"x": 0, "y": 0, "z": 0, "opencda_name": "a: b"},
        opencda={"controller_pid": {"type": "x: y"}},
    )

    config = yaml.safe_load(render_opencda_yaml(document))

    assert config["scenario"]["single_cav_list"][0]["name"] == "a: b"
    assert config["vehicle_base"]["controller"]["type"] == "x: y"


def test_empty_mapping_in_an_attack_list_stays_a_mapping():
    document = _scenario(attacks=[{"name": "a", "stages": [{}]}])

    attack = yaml.safe_load(render_opencda_yaml(document))["attacks"][0]

    assert attack["stages"] == [{}]


def test_camera_count_is_capped_by_the_available_positions():
    document = _scenario(
        rsus=(
            {
                "x": 0,
                "y": 0,
                "z": 0,
                "opencda_sensing": {
                    "camera_num": 9,
                    "camera_positions": [[1, 2, 3, 4]],
                },
            },
        ),
        opencda={"vehicle_cam_num": 9},
    )

    config = yaml.safe_load(render_opencda_yaml(document))
    rsu_camera = config["scenario"]["rsu_list"][0]["sensing"]["perception"]["camera"]
    base_camera = config["vehicle_base"]["sensing"]["perception"]["camera"]

    assert rsu_camera == {"visualize": 0, "num": 1, "positions": [[1, 2, 3, 4]]}
    assert base_camera["num"] == 4


def test_explicit_duplicate_ids_are_refused():
    document = _scenario(
        {"x": 0, "y": 0, "z": 0, "opencda_id": 7},
        {"x": 1, "y": 1, "z": 0, "opencda_id": 7},
    )

    with pytest.raises(GenerationError) as exc:
        render_opencda_yaml(document)

    assert exc.value.code == "opencda.duplicate_id"


def test_default_ids_skip_the_ids_users_chose():
    document = _scenario(
        {"x": 0, "y": 0, "z": 0, "opencda_id": 200},
        {"x": 1, "y": 1, "z": 0},
        rsus=({"x": 0, "y": 0, "z": 0, "opencda_id": -2}, {"x": 1, "y": 1, "z": 0}),
    )

    scenario = yaml.safe_load(render_opencda_yaml(document))["scenario"]

    assert [cav["id"] for cav in scenario["single_cav_list"]] == [200, 300]
    assert [rsu["id"] for rsu in scenario["rsu_list"]] == [-2, -3]


def test_numbers_without_a_finite_value_are_refused():
    document = _scenario({"x": 0, "y": 0, "z": 0, "rotation": 1e308})

    with pytest.raises(NumberOutOfRangeError):
        render_opencda_yaml(document)


def test_free_form_text_is_escaped_so_the_yaml_still_loads():
    document = _scenario(
        attacks=[{"name": "a\x7f", "params": {"note\ud800": "b\x85"}}],
        carla={"weather_override": {"fog_density": 3}},
    )

    attack = yaml.safe_load(render_opencda_yaml(document))["attacks"][0]

    assert attack["name"] == "a\x7f"
