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
    check = scenario_client.post(
        "/api/v1/scenarios/sc-1/validate", json={"revision": 1}
    )

    assert run.status_code == 422
    assert run.json()["detail"]["issues"][0]["code"] == "run.xodr_required"
    assert check.status_code == 200
    assert check.json()["valid"] is False
    assert check.json()["issues"][0]["code"] == "run.xodr_required"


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


def test_saved_scenario_validation(scenario_client, saved_scenario):
    saved_scenario(_group(CAR))

    result = scenario_client.post(
        "/api/v1/scenarios/sc-1/validate", json={"revision": 1}
    ).json()

    assert result["valid"] is False
    assert "route.required" in {issue["code"] for issue in result["issues"]}
