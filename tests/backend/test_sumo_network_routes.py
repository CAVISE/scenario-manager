import hashlib
import json
from pathlib import Path


FIXTURES = Path(__file__).parent / "fixtures" / "config_generation" / "sumo"
NET = (
    '<net><edge id="a"><lane id="a_0" index="0" length="10" shape="0,0 10,0"/>'
    "</edge></net>"
)
SHA = hashlib.sha256(NET.encode()).hexdigest()


def _upload(client, body):
    return client.post(
        "/api/v1/sumo-networks",
        content=body,
        headers={"content-type": "application/xml"},
    )


def test_network_upload_returns_its_hash(scenario_client):
    first = _upload(scenario_client, NET)
    again = _upload(scenario_client, NET)

    assert first.status_code == again.status_code == 200
    assert first.json() == again.json() == {"sha256": SHA}


def test_invalid_or_large_networks_are_refused(scenario_client):
    def chunks():
        yield b"<net>"
        for _ in range(51):
            yield b" " * (1024 * 1024)

    assert _upload(scenario_client, "<osm/>").status_code == 422
    assert _upload(scenario_client, chunks()).status_code == 413


def test_sumo_files_use_the_built_in_network_of_the_map(
    scenario_client, saved_scenario
):
    saved_scenario(
        map_name="Town01", **json.loads((FIXTURES / "town01.json").read_text())
    )

    routes = scenario_client.get("/api/v1/scenarios/sc-1/configs/sumo/routes")
    network = scenario_client.get("/api/v1/scenarios/sc-1/configs/sumo/network")

    assert routes.status_code == 200
    assert routes.text == (FIXTURES / "town01.rou.xml").read_text()
    assert 'filename="Town01.net.xml"' in network.headers["content-disposition"]


def test_sumo_files_use_the_uploaded_network(scenario_client, saved_scenario):
    town01 = (
        Path(__file__).parents[2]
        / "app/config_generation/data/sumo_networks/Town01.net.xml"
    ).read_bytes()
    sha = _upload(scenario_client, town01).json()["sha256"]
    settings = {"sumo": {"network": {"sha256": sha, "file_name": "mine.net.xml"}}}
    saved_scenario(settings=settings)

    network = scenario_client.get("/api/v1/scenarios/sc-1/configs/sumo/network")

    assert network.status_code == 200
    assert network.content == town01
    assert 'filename="Town05.net.xml"' in network.headers["content-disposition"]


def test_missing_networks_are_reported(scenario_client, saved_scenario):
    gone = {"sha256": "1" * 64, "file_name": "mine.net.xml"}
    saved_scenario(map_name="Town01", settings={"sumo": {"network": gone}})

    response = scenario_client.get("/api/v1/scenarios/sc-1/configs/sumo/routes")

    assert response.status_code == 422
    (issue,) = response.json()["detail"]["issues"]
    assert issue["code"] == "sumo.network_not_found"
    assert "mine.net.xml" in issue["message"]


def test_default_archive_leaves_out_sumo_without_a_network(
    scenario_client, saved_scenario
):
    saved_scenario()

    response = scenario_client.get("/api/v1/scenarios/sc-1/configs.zip")

    assert response.status_code == 200
    assert response.headers["x-skipped-generators"] == "sumo"


def test_sumo_config_needs_no_network(scenario_client, saved_scenario):
    saved_scenario()

    response = scenario_client.get("/api/v1/scenarios/sc-1/configs/sumo/config")

    assert response.status_code == 200
    assert './Town05.net.xml"' in response.text
