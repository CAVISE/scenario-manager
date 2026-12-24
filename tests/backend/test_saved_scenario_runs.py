import obstore
import pytest

from app.run_results import read_run_metadata

CAR = {"x": 1, "y": 2, "z": 0}
ROUTED_CAR = {**CAR, "points": [{"x": 5, "y": 6, "z": 0}]}


def _group(*cars):
    return {"vehicle": "car", "path": list(cars)}


def test_saved_scenario_run_is_queued(scenario_client, saved_scenario, run_output):
    saved_scenario(_group(ROUTED_CAR))

    response = scenario_client.post("/api/v1/scenarios/sc-1/runs", json={"revision": 1})

    assert response.status_code == 202
    run_id = response.json()["run_id"]
    assert response.headers["location"] == f"/api/v1/runs/{run_id}"
    metadata = read_run_metadata(run_output / run_id)
    assert (metadata["scenario_id"], metadata["scenario_revision"]) == ("sc-1", 1)


def test_saved_scenario_run_reports_why_it_cannot_run(scenario_client, saved_scenario):
    saved_scenario(_group(CAR))

    response = scenario_client.post("/api/v1/scenarios/sc-1/runs", json={"revision": 1})

    assert response.status_code == 422
    codes = {issue["code"] for issue in response.json()["detail"]["issues"]}
    assert "route.required" in codes


def test_saved_scenario_run_reports_plan_errors_as_issues(
    scenario_client, saved_scenario
):
    saved_scenario(_group(ROUTED_CAR), map_name="osm-area.viewer")

    run = scenario_client.post("/api/v1/scenarios/sc-1/runs", json={"revision": 1})

    assert run.status_code == 422
    assert run.json()["detail"]["issues"][0]["code"] == "run.map_missing"


@pytest.mark.parametrize(
    ("scenario_id", "revision", "status"), [("sc-1", 2, 409), ("x", 1, 404)]
)
def test_saved_scenario_run_checks_the_scenario(
    scenario_client, saved_scenario, scenario_id, revision, status
):
    saved_scenario(_group(ROUTED_CAR))

    response = scenario_client.post(
        f"/api/v1/scenarios/{scenario_id}/runs", json={"revision": revision}
    )

    assert response.status_code == status


def _check_draft(client, *groups, **body):
    return client.post(
        "/api/v1/scenarios/validate",
        json={"map": "Town01", "scenario": list(groups), **body},
    )


def test_preflight_reports_structured_validation_issues(scenario_client):
    response = _check_draft(scenario_client, _group(CAR))

    assert response.status_code == 200
    assert response.json()["valid"] is False
    issue = response.json()["issues"][0]
    assert issue["code"]
    assert issue["message"]
    assert issue["path"] == ["scenario"]


def test_preflight_accepts_a_valid_scenario(scenario_client):
    response = _check_draft(scenario_client, _group(ROUTED_CAR))

    assert response.status_code == 200
    assert response.json() == {
        "valid": True,
        "issues": [
            {
                "code": "rsu.missing",
                "message": "No roadside unit is configured; V2X coverage cannot be evaluated.",
                "path": [],
                "severity": "warning",
                "entity_id": None,
            }
        ],
    }


def test_preflight_checks_the_draft_without_saving_it(
    scenario_client, saved_scenario, db_session
):
    from app.models import Scenario
    from app.routers import simulation

    row = saved_scenario(_group(CAR))
    saved = (row.revision, row.scenario_text)

    response = _check_draft(scenario_client, _group(ROUTED_CAR))

    assert response.json()["valid"] is True
    db_session.refresh(row)
    assert (row.revision, row.scenario_text) == saved
    assert db_session.query(Scenario).count() == 1
    assert simulation._run_repository.method_calls == []


def test_preflight_takes_the_carla_opendrive_of_a_profile_map_from_storage(
    scenario_client, store
):
    group = _group(ROUTED_CAR)

    missing = _check_draft(scenario_client, group, map="osm-area.viewer")
    obstore.put(store, "assets/maps/osm-area.xodr", b"<OpenDRIVE></OpenDRIVE>")
    stored = _check_draft(scenario_client, group, map="osm-area.viewer")

    assert missing.json()["issues"][0]["code"] == "run.map_missing"
    assert stored.json()["valid"] is True


def test_preflight_reports_content_a_save_would_refuse(scenario_client):
    draft = {"format_version": 2, "scenario_text": [], "settings": {"max_ticks": 10001}}

    response = scenario_client.post(
        "/api/v1/scenarios/validate", json={"map": "Town01", "scenario": draft}
    )

    assert response.status_code == 200
    assert response.json()["valid"] is False
    paths = [issue["path"] for issue in response.json()["issues"]]
    assert paths == [["scenario", "settings", "max_ticks"]]


def test_a_stored_map_outside_the_catalog_runs_on_the_default_map(
    scenario_client, saved_scenario, run_output
):
    saved_scenario(_group(ROUTED_CAR), map_name="../escaped")

    response = scenario_client.post("/api/v1/scenarios/sc-1/runs", json={"revision": 1})

    assert response.status_code == 202
    assert response.json()["map"] == "Town03"
    assert response.json()["run_id"].startswith("Town03_")
    assert not (run_output.parent / "escaped").exists()


def test_the_run_limit_counts_all_scenarios_together(scenario_client):
    statuses = [
        scenario_client.post(
            f"/api/v1/scenarios/sc-{index}/runs", json={"revision": 1}
        ).status_code
        for index in range(6)
    ]

    assert statuses == [404] * 5 + [429]
