import pytest
from pydantic import ValidationError

from app.schemas import (
    RunRequest,
    UpdateScenarioRequest,
    UploadScenarioRequest,
)


def test_upload_rejects_empty_name():
    with pytest.raises(ValidationError):
        UploadScenarioRequest(name_of_scenario="   ")


def test_upload_rejects_invalid_scenario_id():
    with pytest.raises(ValidationError):
        UploadScenarioRequest(
            name_of_scenario="Test",
            scenario_id="bad id!",
        )


def test_upload_accepts_opendrive_in_file_field():
    body = UploadScenarioRequest(
        name_of_scenario="Test",
        file_="<?xml version='1.0'?><OpenDRIVE></OpenDRIVE>",
    )
    assert body.file_.startswith("<?xml")


def test_upload_rejects_file_name_in_file_field():
    with pytest.raises(ValidationError):
        UploadScenarioRequest(name_of_scenario="Test", file_="Town10HD.xodr")


def test_upload_rejects_invalid_vehicle_type():
    with pytest.raises(ValidationError):
        UploadScenarioRequest(
            name_of_scenario="Test",
            scenario=[{"vehicle": "truck", "path": [{"x": 0, "y": 0, "z": 0}]}],
        )


def test_update_requires_valid_scenario_id():
    with pytest.raises(ValidationError):
        UpdateScenarioRequest(scenario_id="")


def test_start_simulation_requires_car_with_route(open_cda_yaml):
    with pytest.raises(ValidationError):
        RunRequest(
            map="Town10HD",
            opencda_config_yaml=open_cda_yaml,
            scenario=[{"vehicle": "car", "path": [{"x": 0, "y": 0, "z": 0}]}],
        )


def test_start_simulation_requires_open_cda_yaml():
    with pytest.raises(ValidationError):
        RunRequest(
            map="Town10HD",
            scenario=[
                {
                    "vehicle": "car",
                    "path": [
                        {
                            "x": 0,
                            "y": 0,
                            "z": 0,
                            "points": [{"x": 10, "y": 0, "z": 0}],
                        }
                    ],
                }
            ],
        )


def test_start_simulation_accepts_valid_payload(open_cda_yaml):
    body = RunRequest(
        map="Town10HD",
        opencda_config_yaml=open_cda_yaml,
        scenario=[
            {
                "vehicle": "car",
                "path": [
                    {
                        "x": 0,
                        "y": 0,
                        "z": 0,
                        "points": [{"id": 0, "x": 10, "y": 0, "z": 0}],
                    }
                ],
            }
        ],
    )
    assert body.map == "Town10HD"


@pytest.mark.parametrize(
    "bad_map",
    [
        "../escaped_marker",
        "../../tmp/pwned",
        "/etc/passwd",
        "a/../../b",
        "..\\..\\windows",
    ],
)
def test_run_request_rejects_map_path_traversal(open_cda_yaml, bad_map):
    route = {"x": 0, "y": 0, "z": 0, "points": [{"x": 10, "y": 0, "z": 0}]}

    with pytest.raises(ValidationError):
        RunRequest(
            map=bad_map,
            opencda_config_yaml=open_cda_yaml,
            scenario=[{"vehicle": "car", "path": [route]}],
        )


@pytest.mark.parametrize("map_name", ["osm-area", "my_custom-map_01"])
def test_run_request_accepts_map_names_with_dashes_and_underscores(
    open_cda_yaml, map_name
):
    route = {"x": 0, "y": 0, "z": 0, "points": [{"x": 10, "y": 0, "z": 0}]}

    body = RunRequest(
        map=map_name,
        opencda_config_yaml=open_cda_yaml,
        scenario=[{"vehicle": "car", "path": [route]}],
    )

    assert body.map == map_name
