import io
import zipfile

import yaml

from app.dependencies import get_scenario_config_service
from app.services.scenario_config_service import (
    ConfigGenerationError,
    ConfigIssue,
)

CAR_GROUP = {"vehicle": "car", "path": [{"x": 1, "y": 2, "z": 0}]}
OPENCDA = "/api/v1/scenarios/sc-1/configs/opencda/config"


def test_catalog_lists_generators_and_their_files(scenario_client):
    catalog = scenario_client.get("/api/v1/config-generators").json()

    opencda = next(item for item in catalog if item["key"] == "opencda")
    assert opencda["files"] == [{"key": "config", "title": "Scenario config"}]


def test_opencda_config_is_built_from_the_saved_scenario(
    scenario_client, saved_scenario
):
    saved_scenario(CAR_GROUP)

    response = scenario_client.get(OPENCDA)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/yaml")
    assert response.headers["etag"] == 'W/"1"'
    assert 'filename="opencda_config.yaml"' in response.headers["content-disposition"]
    config = yaml.safe_load(response.text)
    assert config["world"]["town"] == "Town05"
    assert config["scenario"]["single_cav_list"][0]["spawn_position"][:2] == [1, 2]


def test_stale_revision_is_refused(scenario_client, saved_scenario):
    saved_scenario(CAR_GROUP)

    assert scenario_client.get(OPENCDA, params={"revision": 2}).status_code == 409


def test_unknown_scenario_generator_or_file_is_not_found(
    scenario_client, saved_scenario
):
    saved_scenario(CAR_GROUP)

    for path in (
        "missing/configs/opencda/config",
        "sc-1/configs/x/config",
        "sc-1/configs/opencda/x",
    ):
        assert scenario_client.get(f"/api/v1/scenarios/{path}").status_code == 404


def test_archive_contains_the_requested_generators(scenario_client, saved_scenario):
    saved_scenario(CAR_GROUP)

    response = scenario_client.get(
        "/api/v1/scenarios/sc-1/configs.zip", params={"generator": "opencda"}
    )

    assert response.status_code == 200
    assert 'filename="sc-1-r1-configs.zip"' in response.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.namelist() == ["opencda/opencda_config.yaml"]


def test_generation_failure_is_reported_as_issues(scenario_client):
    class FailingService:
        def file(self, *args):
            raise ConfigGenerationError(
                [ConfigIssue("sumo", "sumo.network_missing", "No SUMO network")]
            )

    app = scenario_client.app
    app.dependency_overrides[get_scenario_config_service] = FailingService
    try:
        response = scenario_client.get("/api/v1/scenarios/sc-1/configs/sumo/routes")
    finally:
        app.dependency_overrides.pop(get_scenario_config_service)

    assert response.status_code == 422
    (issue,) = response.json()["detail"]["issues"]
    assert issue["code"] == "sumo.network_missing"
    assert issue["path"] == ["sumo"]


def test_archive_of_a_revision_is_byte_stable(scenario_client, saved_scenario):
    saved_scenario(CAR_GROUP)
    url = "/api/v1/scenarios/sc-1/configs.zip"

    first, second = scenario_client.get(url), scenario_client.get(url)

    assert first.status_code == 200
    assert first.content == second.content


def test_numbers_out_of_range_are_reported_not_crashed(scenario_client, saved_scenario):
    saved_scenario(
        {"vehicle": "car", "path": [{"x": 1, "y": 2, "z": 0, "rotation": 1e308}]},
    )

    response = scenario_client.get(OPENCDA)

    assert response.status_code == 422
    (issue,) = response.json()["detail"]["issues"]
    assert issue["code"] == "generation.number_out_of_range"
