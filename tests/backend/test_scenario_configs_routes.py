import io
import json
import zipfile
from pathlib import Path

import yaml
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session


CAR_GROUP = {"vehicle": "car", "path": [{"x": 1, "y": 2, "z": 0}]}
OPENCDA = "/api/v1/scenarios/sc-1/configs/opencda/config"
SUMO = "/api/v1/scenarios/sc-1/configs/sumo"
STRAIGHT_ROAD = Path(__file__).parent / "fixtures/config_generation/sumo/straight.xodr"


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
    assert 'filename="opencda_config.yaml"' in response.headers["content-disposition"]
    config = yaml.safe_load(response.text)
    assert config["world"]["town"] == "Town05"
    assert config["scenario"]["single_cav_list"][0]["spawn_position"][:2] == [1, 2]


def _spawn(response):
    single_cav_list = yaml.safe_load(response.text)["scenario"]["single_cav_list"]
    return single_cav_list[0]["spawn_position"][:2]


def test_an_older_version_is_exported_after_a_new_one_is_saved(
    scenario_client, saved_scenario
):
    saved_scenario(CAR_GROUP)
    moved = {"vehicle": "car", "path": [{"x": 7, "y": 8, "z": 0}]}
    scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "scenario": {"scenario_text": [moved]}},
    )

    old = scenario_client.get(OPENCDA, params={"revision": 1})
    default = scenario_client.get(OPENCDA)
    archive = scenario_client.get(
        "/api/v1/scenarios/sc-1/configs.zip", params={"revision": 1}
    )

    assert (_spawn(old), _spawn(default)) == ([1, 2], [7, 8])
    assert 'filename="sc-1-r1-configs.zip"' in archive.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(archive.content)) as files:
        config = yaml.safe_load(files.read("opencda/opencda_config.yaml"))
    assert config["scenario"]["single_cav_list"][0]["spawn_position"][:2] == [1, 2]


def test_an_unknown_version_is_not_found(scenario_client, saved_scenario):
    saved_scenario(CAR_GROUP)

    for path in (OPENCDA, "/api/v1/scenarios/sc-1/configs.zip"):
        response = scenario_client.get(path, params={"revision": 9})
        assert response.status_code == 404
        assert "no version 9" in response.json()["detail"]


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


def test_archive_holds_the_files_of_every_generator(scenario_client, saved_scenario):
    saved_scenario(CAR_GROUP)

    response = scenario_client.get("/api/v1/scenarios/sc-1/configs.zip")

    assert response.status_code == 200
    assert 'filename="sc-1-r1-configs.zip"' in response.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert "opencda/opencda_config.yaml" in archive.namelist()


def test_archive_of_a_revision_is_byte_stable(scenario_client, saved_scenario):
    saved_scenario(CAR_GROUP)
    url = "/api/v1/scenarios/sc-1/configs.zip"

    first, second = scenario_client.get(url), scenario_client.get(url)

    assert first.status_code == 200
    assert first.content == second.content


def test_sumo_network_is_built_from_the_saved_map(scenario_client, saved_scenario):
    saved_scenario(map_name="Town01", opendrive=STRAIGHT_ROAD.read_text())

    response = scenario_client.get(f"{SUMO}/network")

    assert response.status_code == 200
    assert 'filename="Town01.net.xml"' in response.headers["content-disposition"]
    assert '<edge id="-1" from="1.begin" to="1.end"' in response.text


def test_archive_holds_the_sumo_files_of_a_saved_map(scenario_client, saved_scenario):
    saved_scenario(map_name="Town01", opendrive=STRAIGHT_ROAD.read_text())

    response = scenario_client.get("/api/v1/scenarios/sc-1/configs.zip")

    assert "x-skipped-generators" not in response.headers
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert "sumo/Town01.net.xml" in archive.namelist()


def test_maps_with_their_own_carla_opendrive_get_no_sumo_network(
    scenario_client, saved_scenario
):
    saved_scenario(
        map_name="strogino-smoke-certified.viewer",
        opendrive=STRAIGHT_ROAD.read_text(),
    )

    response = scenario_client.get(f"{SUMO}/routes")

    assert response.status_code == 422
    (issue,) = response.json()["detail"]["issues"]
    assert issue["code"] == "sumo.network_missing"


def test_archive_without_a_saved_map_leaves_out_sumo(scenario_client, saved_scenario):
    saved_scenario()

    response = scenario_client.get("/api/v1/scenarios/sc-1/configs.zip")

    assert response.status_code == 200
    assert response.headers["x-skipped-generators"] == "sumo"


def test_sumo_config_needs_no_network(scenario_client, saved_scenario):
    saved_scenario()

    response = scenario_client.get(f"{SUMO}/config")

    assert response.status_code == 200
    assert './Town05.net.xml"' in response.text


def test_a_scenario_saved_before_versions_is_exported_after_the_migration(tmp_path):
    from app.database import get_session
    from main import app

    url = f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "20261107_01")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO scenarios (scenario_id, name_of_scenario, revision, map,"
                " scenario_text) VALUES ('legacy', 'Legacy', 4, 'Town01', :blob)"
            ),
            {"blob": json.dumps({"scenario_text": [CAR_GROUP]})},
        )
    command.upgrade(config, "head")

    def session():
        with Session(engine) as database:
            yield database

    app.dependency_overrides[get_session] = session
    try:
        client = TestClient(app)
        path = "/api/v1/scenarios/legacy/configs/opencda/config"
        default = client.get(path)
        saved = client.get(path, params={"revision": 4})
        missing = client.get(path, params={"revision": 1})
    finally:
        app.dependency_overrides.pop(get_session, None)
        engine.dispose()

    assert default.status_code == saved.status_code == 200
    assert yaml.safe_load(default.text)["world"]["town"] == "Town01"
    assert _spawn(saved) == [1, 2]
    assert missing.status_code == 404
