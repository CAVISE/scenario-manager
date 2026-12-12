"""The OpenCDA generator.

Each *.yaml in fixtures/config_generation/opencda is the expected config for
the matching *.json scenario.
"""

import json
from pathlib import Path

import pytest
import yaml

from app.config_generation.document import ScenarioDocument
from app.config_generation.generator import GenerationError
from app.config_generation.generators.opencda.generator import OpenCdaGenerator
from app.opencda_config import parse_open_cda_yaml

FIXTURES = Path(__file__).parent / "fixtures" / "config_generation" / "opencda"
CONTRACT = (
    Path(__file__).parents[2]
    / "contracts"
    / "opencda"
    / "representative-runtime-config.yaml"
)
ORIGIN = {"x": 0, "y": 0, "z": 0}


def _group(vehicle: str, *items: dict) -> dict:
    return {"vehicle": vehicle, "path": [{**ORIGIN, **item} for item in items]}


def _yaml(document: ScenarioDocument) -> str:
    (generated,) = OpenCdaGenerator().generate(document)
    return generated.content


def _fixture(scenario_document, case: str) -> ScenarioDocument:
    blob = json.loads((FIXTURES / f"{case}.json").read_text())
    return scenario_document(*blob["scenario_text"], **blob["settings"])


@pytest.mark.parametrize("case", ["full", "aim_check"])
def test_matches_the_expected_config(scenario_document, case):
    document = _fixture(scenario_document, case)

    assert _yaml(document) == (FIXTURES / f"{case}.yaml").read_text()


def test_matches_the_runtime_contract(scenario_document):
    document = scenario_document(
        _group("car", {"x": 1.005, "y": 2.004, "points": [{"x": 10, "y": 20, "z": 0}]}),
        _group("RSU", {"x": 1, "y": 2, "z": 3, "range": 300, "beacon_interval": 100}),
    )

    # The contract is shared with other implementations, so it is compared as data.
    assert yaml.safe_load(_yaml(document)) == yaml.safe_load(CONTRACT.read_text())


@pytest.mark.parametrize("case", ["full", "aim_check"])
def test_output_passes_the_runtime_validation(scenario_document, case):
    parse_open_cda_yaml(_yaml(_fixture(scenario_document, case)))


def test_default_ids_follow_the_list_position_and_skip_chosen_ids(
    scenario_document,
):
    document = scenario_document(
        _group("car", {"id": "7abc"}, {"opencda_id": 300}, {}),
        _group("RSU", {"opencda_id": -2}, {}),
    )

    scenario = yaml.safe_load(_yaml(document))["scenario"]

    assert [cav["id"] for cav in scenario["single_cav_list"]] == [100, 300, 400]
    assert [rsu["id"] for rsu in scenario["rsu_list"]] == [-2, -3]


def test_explicit_duplicate_ids_are_refused(scenario_document):
    document = scenario_document(_group("car", {"opencda_id": 7}, {"opencda_id": 7}))

    with pytest.raises(GenerationError) as exc:
        _yaml(document)

    assert exc.value.code == "opencda.duplicate_id"


def test_empty_sensing_override_keeps_the_vehicle_base_sensing(scenario_document):
    document = scenario_document(_group("car", {"opencda_sensing": {}}))

    cav = yaml.safe_load(_yaml(document))["scenario"]["single_cav_list"][0]

    assert "sensing" not in cav


def test_empty_mapping_in_an_attack_list_stays_a_mapping(scenario_document):
    document = scenario_document(attacks=[{"name": "a", "stages": [{}]}])

    attack = yaml.safe_load(_yaml(document))["attacks"][0]

    assert attack["stages"] == [{}]


def test_camera_count_is_capped_by_the_available_positions(scenario_document):
    sensing = {"camera_num": 9, "camera_positions": [[1, 2, 3, 4]]}
    document = scenario_document(
        _group("RSU", {"opencda_sensing": sensing}),
        opencda={"vehicle_cam_num": 9},
    )

    config = yaml.safe_load(_yaml(document))
    rsu_camera = config["scenario"]["rsu_list"][0]["sensing"]["perception"]["camera"]
    base_camera = config["vehicle_base"]["sensing"]["perception"]["camera"]

    assert rsu_camera == {"visualize": 0, "num": 1, "positions": [[1, 2, 3, 4]]}
    assert base_camera["num"] == 4


def test_numbers_without_a_finite_value_are_refused(scenario_document):
    document = scenario_document(_group("car", {"rotation": 1e308}))

    with pytest.raises(GenerationError) as exc:
        _yaml(document)

    assert exc.value.code == "generation.number_out_of_range"


def test_free_form_text_reads_back_unchanged(scenario_document):
    document = scenario_document(
        attacks=[{"name": "a\x7f", "params": {"note\ud800": "b\x85"}}]
    )

    attack = yaml.safe_load(_yaml(document))["attacks"][0]

    assert attack == {"name": "a\x7f", "params": {"note\ud800": "b\x85"}}
