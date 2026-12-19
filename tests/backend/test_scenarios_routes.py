import hashlib
import json

import obstore
import pytest

from sqlalchemy import func, select

from app.models import Scenario, SimulationRun
from app.scenario_format.settings import SimulationSettings
from app.scenario_validation import extract_scenario_groups


def add_scenario(db_session, **overrides) -> Scenario:
    values = {
        "scenario_id": "sc-1",
        "name_of_scenario": "Scenario One",
        "scenario_text": json.dumps({"key": "val"}),
        "preview": "preview",
        "annotation": "note",
    }
    values.update(overrides)
    scenario = Scenario(**values)
    db_session.add(scenario)
    db_session.commit()
    return scenario


def test_list_scenarios_returns_paginated_list(scenario_client, db_session):
    add_scenario(db_session, name_of_scenario="My Scenario")
    response = scenario_client.get("/api/v1/scenarios")

    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["scenario_id"] == "sc-1"
    assert data["items"][0]["name"] == "My Scenario"


def test_list_scenarios_empty(scenario_client):
    response = scenario_client.get("/api/v1/scenarios")
    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_get_scenario_returns_detail(scenario_client, db_session):
    add_scenario(db_session)
    response = scenario_client.get("/api/v1/scenarios/sc-1")

    assert response.status_code == 200
    data = response.json()
    assert data["scenario_id"] == "sc-1"
    assert data["scenario_text"] == {"key": "val"}
    assert data["revision"] == 1


def test_get_scenario_404_when_missing(scenario_client):
    response = scenario_client.get("/api/v1/scenarios/missing")
    assert response.status_code == 404
    assert response.json()["detail"] == "Scenario not found"


def test_get_scenario_handles_invalid_json_text(scenario_client, db_session):
    add_scenario(db_session, scenario_id="sc-2", scenario_text="not-valid-json")
    response = scenario_client.get("/api/v1/scenarios/sc-2")

    assert response.status_code == 200
    assert response.json()["scenario_text"] == "not-valid-json"


def test_create_scenario_success(scenario_client, db_session):
    response = scenario_client.post(
        "/api/v1/scenarios",
        json={"name_of_scenario": "New Scenario", "scenario_id": "sc-new"},
    )

    assert response.status_code == 201
    assert response.json()["status"] == "success"
    assert response.json()["revision"] == 1
    assert (
        db_session.scalar(
            select(Scenario.name_of_scenario).where(Scenario.scenario_id == "sc-new")
        )
        == "New Scenario"
    )


def test_create_scenario_409_when_id_exists(scenario_client, db_session):
    add_scenario(db_session, scenario_id="sc-existing")
    response = scenario_client.post(
        "/api/v1/scenarios",
        json={"name_of_scenario": "Dupe", "scenario_id": "sc-existing"},
    )

    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]
    assert db_session.scalar(select(func.count()).select_from(Scenario)) == 1


def test_create_scenario_requires_name(scenario_client):
    response = scenario_client.post("/api/v1/scenarios", json={"scenario_id": "sc-1"})
    assert response.status_code == 422


def test_create_scenario_generates_id_when_omitted(scenario_client, db_session):
    # The frontend no longer lets a user type a scenario_id at all (see
    # ScenarioControlWidget) -- the only way a new scenario gets an id
    # is the server generating one, which is what happens when the
    # caller doesn't supply one.
    response = scenario_client.post(
        "/api/v1/scenarios", json={"name_of_scenario": "No Id Given"}
    )

    assert response.status_code == 201
    body = response.json()
    generated_id = body.get("scenario_id")
    assert generated_id
    assert (
        db_session.scalar(
            select(Scenario.name_of_scenario).where(
                Scenario.scenario_id == generated_id
            )
        )
        == "No Id Given"
    )


def test_create_scenario_generated_ids_are_unique(scenario_client, db_session):
    ids = set()
    for _ in range(5):
        response = scenario_client.post(
            "/api/v1/scenarios", json={"name_of_scenario": "Batch"}
        )
        assert response.status_code == 201
        ids.add(response.json()["scenario_id"])
    assert len(ids) == 5


def test_create_scenario_accepts_scenario_array(scenario_client, db_session):
    scenario = [{"vehicle": "car", "path": [{"x": 0, "y": 0, "z": 0}]}]
    response = scenario_client.post(
        "/api/v1/scenarios",
        json={
            "name_of_scenario": "Array Scenario",
            "scenario_id": "sc-array",
            "scenario": scenario,
        },
    )

    assert response.status_code == 201
    stored = db_session.scalar(
        select(Scenario.scenario_text).where(Scenario.scenario_id == "sc-array")
    )
    assert json.loads(stored) == {"scenario_text": scenario}


def test_create_scenario_stores_map(scenario_client, db_session):
    response = scenario_client.post(
        "/api/v1/scenarios",
        json={
            "name_of_scenario": "Mapped Scenario",
            "scenario_id": "sc-mapped",
            "map": "Town05",
        },
    )

    assert response.status_code == 201
    assert (
        db_session.scalar(
            select(Scenario.map).where(Scenario.scenario_id == "sc-mapped")
        )
        == "Town05"
    )


def test_update_scenario_success(scenario_client, db_session):
    add_scenario(db_session)
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "scenario_name": "Updated Name"},
    )

    assert response.status_code == 200
    assert response.json()["scenario_id"] == "sc-1"
    assert response.json()["revision"] == 2
    db_session.expire_all()
    assert (
        db_session.scalar(
            select(Scenario.name_of_scenario).where(Scenario.scenario_id == "sc-1")
        )
        == "Updated Name"
    )


def test_update_scenario_rejects_stale_revision(scenario_client, db_session):
    add_scenario(db_session)
    first_update = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={
            "scenario_id": "sc-1",
            "scenario_name": "First update",
            "expected_revision": 1,
        },
    )
    assert first_update.status_code == 200

    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={
            "scenario_id": "sc-1",
            "scenario_name": "Stale update",
            "expected_revision": 1,
        },
    )

    assert response.status_code == 409
    assert "changed in another session" in response.json()["detail"]


def test_update_scenario_updates_opendrive(scenario_client, db_session):
    add_scenario(db_session)
    file_content = "<OpenDRIVE><road name='updated'/></OpenDRIVE>"
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "file_": file_content},
    )

    assert response.status_code == 200
    assert scenario_client.get("/api/v1/scenarios/sc-1").json()["file_"] == file_content


def test_update_scenario_can_clear_preview(scenario_client, db_session):
    add_scenario(db_session, preview="data:image/png;base64,old-preview")
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "preview": None},
    )

    assert response.status_code == 200
    db_session.expire_all()
    assert (
        db_session.scalar(
            select(Scenario.preview).where(Scenario.scenario_id == "sc-1")
        )
        is None
    )


def test_update_scenario_404_when_missing(scenario_client):
    response = scenario_client.patch(
        "/api/v1/scenarios/missing",
        json={"scenario_id": "missing", "scenario_name": "Name"},
    )
    assert response.status_code == 404


_A_CAR_ON_TOWN03 = {
    "scenario_text": [
        {
            "vehicle": "car",
            "path": [{"x": 10.0, "y": 20.0, "z": 0.3}],
        }
    ]
}


def test_update_scenario_sets_map_on_empty_scenario_with_no_prior_map(
    scenario_client, db_session
):
    # Nothing to conflict with: no stored map, and no existing content
    # (default scenario_text is {"key": "val"}, which has no "vehicle"
    # groups) -- this is establishing the map for the first time.
    add_scenario(db_session, scenario_text=json.dumps({}))
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "map": "Town01"},
    )

    assert response.status_code == 200
    db_session.expire_all()
    assert (
        db_session.scalar(select(Scenario.map).where(Scenario.scenario_id == "sc-1"))
        == "Town01"
    )


def test_update_scenario_409_when_map_change_empties_scene(scenario_client, db_session):
    # The original bug this guards against: an existing scenario still
    # carrying placed cars/RSUs is saved under a different map with an
    # empty scene attached (as when the CARLA-tab map dropdown is used
    # directly, which never clears the scene, and the stale cars ride
    # along -- or, the other direction, the scene genuinely was cleared
    # by the map picker but the still-old scenario_id is reused). No
    # map_change_confirmed flag can bypass this -- it isn't read at all.
    add_scenario(db_session, map="Town03", scenario_text=json.dumps(_A_CAR_ON_TOWN03))
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={
            "scenario_id": "sc-1",
            "map": "Town01",
            "scenario": {"scenario_text": []},
            "map_change_confirmed": True,  # must NOT bypass the check
        },
    )

    assert response.status_code == 409
    assert "explicit_clear" in response.json()["detail"]
    db_session.expire_all()
    assert (
        db_session.scalar(select(Scenario.map).where(Scenario.scenario_id == "sc-1"))
        == "Town03"
    )


def test_update_scenario_allows_map_change_when_scene_is_omitted(
    scenario_client, db_session
):
    add_scenario(db_session, map="Town03", scenario_text=json.dumps(_A_CAR_ON_TOWN03))
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "map": "Town01"},
    )

    assert response.status_code == 200
    db_session.expire_all()
    assert (
        db_session.scalar(select(Scenario.map).where(Scenario.scenario_id == "sc-1"))
        == "Town01"
    )


def test_update_scenario_409_wipes_scene_even_without_map_change(
    scenario_client, db_session
):
    # The broader gap: emptying an existing scenario's scene is blocked
    # regardless of whether the map is involved at all -- a save that
    # only meant to rename the scenario but accidentally carried an
    # empty scenario field must not silently erase existing cars/RSUs.
    add_scenario(db_session, map="Town03", scenario_text=json.dumps(_A_CAR_ON_TOWN03))
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={
            "scenario_id": "sc-1",
            "scenario_name": "Renamed",
            "scenario": {"scenario_text": []},
        },
    )

    assert response.status_code == 409
    db_session.expire_all()
    row_text = db_session.scalar(
        select(Scenario.scenario_text).where(Scenario.scenario_id == "sc-1")
    )
    assert json.loads(row_text) == _A_CAR_ON_TOWN03


def test_update_scenario_explicit_clear_allows_wipe(scenario_client, db_session):
    add_scenario(db_session, map="Town03", scenario_text=json.dumps(_A_CAR_ON_TOWN03))
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={
            "scenario_id": "sc-1",
            "scenario": {"scenario_text": []},
            "explicit_clear": True,
        },
    )

    assert response.status_code == 200
    db_session.expire_all()
    row_text = db_session.scalar(
        select(Scenario.scenario_text).where(Scenario.scenario_id == "sc-1")
    )
    assert extract_scenario_groups(json.loads(row_text)) in ([], [{}])
    assert not any(g.get("path") for g in extract_scenario_groups(json.loads(row_text)))


def test_update_scenario_explicit_clear_allows_map_change_too(
    scenario_client, db_session
):
    add_scenario(db_session, map="Town03", scenario_text=json.dumps(_A_CAR_ON_TOWN03))
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={
            "scenario_id": "sc-1",
            "map": "Town01",
            "scenario": {"scenario_text": []},
            "explicit_clear": True,
        },
    )

    assert response.status_code == 200
    db_session.expire_all()
    assert (
        db_session.scalar(select(Scenario.map).where(Scenario.scenario_id == "sc-1"))
        == "Town01"
    )


def test_update_scenario_409_even_when_stored_map_was_unset(
    scenario_client, db_session
):
    # A legacy row with map=None (pre-migration, or never given one)
    # still has real content, and emptying it is not treated as a free
    # pass just because map was never recorded.
    add_scenario(db_session, map=None, scenario_text=json.dumps(_A_CAR_ON_TOWN03))
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={
            "scenario_id": "sc-1",
            "map": "Town01",
            "scenario": {"scenario_text": []},
        },
    )

    assert response.status_code == 409


def test_update_scenario_rejects_map_change_with_new_content_present(
    scenario_client, db_session
):
    # Coordinates are map-relative. Updating a saved scenario in place
    # would silently move its objects onto unrelated roads.
    add_scenario(db_session, map="Town03", scenario_text=json.dumps(_A_CAR_ON_TOWN03))
    new_content = {
        "scenario_text": [{"vehicle": "car", "path": [{"x": 1.0, "y": 2.0, "z": 0.0}]}]
    }
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "map": "Town01", "scenario": new_content},
    )

    assert response.status_code == 409
    assert "cannot change maps" in response.json()["detail"]
    db_session.expire_all()
    assert (
        db_session.scalar(select(Scenario.map).where(Scenario.scenario_id == "sc-1"))
        == "Town03"
    )


def test_update_scenario_same_map_not_blocked(scenario_client, db_session):
    add_scenario(db_session, map="Town01", scenario_text=json.dumps(_A_CAR_ON_TOWN03))
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={
            "scenario_id": "sc-1",
            "map": "Town01",
            "scenario": _A_CAR_ON_TOWN03,
            "scenario_name": "Renamed",
        },
    )

    assert response.status_code == 200
    assert not response.json().get("warning")


def test_update_scenario_without_map_field_skips_check(scenario_client, db_session):
    # A caller that doesn't send map at all isn't asserting anything
    # about the map this call -- must not be blocked (or warned) even
    # though the stored map is set and the scenario has content, as
    # long as it isn't emptying the scene.
    add_scenario(db_session, map="Town03", scenario_text=json.dumps(_A_CAR_ON_TOWN03))
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "annotation": "just a note update"},
    )

    assert response.status_code == 200
    assert not response.json().get("warning")


def test_delete_scenario_success(scenario_client, db_session):
    add_scenario(db_session)
    response = scenario_client.delete("/api/v1/scenarios/sc-1")

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    assert db_session.scalar(select(func.count()).select_from(Scenario)) == 0


def test_delete_scenario_404_when_missing(scenario_client):
    response = scenario_client.delete("/api/v1/scenarios/missing")
    assert response.status_code == 404
    assert response.json()["detail"] == "Scenario not found"


CAR_GROUP = {"vehicle": "car", "path": [{"x": 1, "y": 2, "z": 0}]}


def _stored_blob(db_session, scenario_id: str) -> dict:
    db_session.expire_all()
    text = db_session.scalar(
        select(Scenario.scenario_text).where(Scenario.scenario_id == scenario_id)
    )
    return json.loads(text)


def test_get_scenario_returns_the_content_in_the_current_format(
    scenario_client, db_session
):
    stored = {"scenario_text": [CAR_GROUP]}
    add_scenario(db_session, scenario_text=json.dumps(stored))

    data = scenario_client.get("/api/v1/scenarios/sc-1").json()

    assert data["scenario_text"] == stored
    content = data["content"]
    assert content["format_version"] == 2
    (car,) = content["scenario_text"][0]["path"]
    assert "opencda_id" not in car and "map_offsets" not in content
    assert content["settings"] == SimulationSettings().model_dump(
        mode="json", exclude_none=True
    )


def test_format_1_save_onto_a_format_2_scenario_is_a_conflict(
    scenario_client, db_session
):
    add_scenario(
        db_session, scenario_text=json.dumps({"format_version": 2, "scenario_text": []})
    )

    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "scenario": {"scenario_text": [CAR_GROUP]}},
    )

    assert response.status_code == 409
    assert "newer editor" in response.json()["detail"]


def test_format_2_save_is_checked(scenario_client, db_session):
    add_scenario(db_session, scenario_text=json.dumps({"format_version": 2}))
    red_car = {"vehicle": "car", "path": [{"x": 1, "y": 2, "z": 0, "color": "red"}]}

    def save(*groups):
        scenario = {"format_version": 2, "scenario_text": list(groups)}
        return scenario_client.patch(
            "/api/v1/scenarios/sc-1", json={"scenario_id": "sc-1", "scenario": scenario}
        )

    invalid = save(red_car)
    saved = save(CAR_GROUP)

    assert invalid.status_code == 422
    assert invalid.json()["detail"][0]["loc"][:2] == ["body", "scenario"]
    assert saved.status_code == 200
    stored = _stored_blob(db_session, "sc-1")
    assert stored["format_version"] == 2
    assert stored["scenario_text"][0]["path"][0]["x"] == 1


def test_map_change_drops_the_stored_map_offsets(scenario_client, db_session):
    add_scenario(
        db_session,
        map="Town01",
        scenario_text=json.dumps(
            {"format_version": 2, "map_offsets": {"x": 10, "y": 20}}
        ),
    )

    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={
            "scenario_id": "sc-1",
            "map": "Town05",
            "scenario": {"format_version": 2, "scenario_text": [CAR_GROUP]},
        },
    )

    assert response.status_code == 200
    assert "map_offsets" not in _stored_blob(db_session, "sc-1")


def test_a_map_change_without_the_scene_drops_the_stored_map_offsets(
    scenario_client, db_session
):
    add_scenario(
        db_session,
        map="Town01",
        scenario_text=json.dumps(
            {"format_version": 2, "map_offsets": {"x": 10, "y": 20}}
        ),
    )

    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1", json={"scenario_id": "sc-1", "map": "Town05"}
    )

    assert response.status_code == 200
    assert "map_offsets" not in _stored_blob(db_session, "sc-1")


def test_a_new_opendrive_alone_drops_the_stored_map_offsets(
    scenario_client, db_session
):
    add_scenario(
        db_session,
        map="Town01",
        scenario_text=json.dumps(
            {"format_version": 2, "map_offsets": {"x": 10, "y": 20}}
        ),
    )

    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "file_": "<OpenDRIVE><header/></OpenDRIVE>"},
    )

    assert response.status_code == 200
    assert "map_offsets" not in _stored_blob(db_session, "sc-1")


def test_group_with_an_unhashable_vehicle_is_a_validation_error(scenario_client):
    response = scenario_client.post(
        "/api/v1/scenarios",
        json={"name_of_scenario": "S", "scenario": [{"vehicle": ["car"], "path": []}]},
    )

    assert response.status_code == 422


def test_concurrent_save_of_the_same_revision_is_a_conflict(
    scenario_client, db_session
):
    from sqlalchemy import text

    add_scenario(db_session)
    db_session.scalar(select(Scenario).where(Scenario.scenario_id == "sc-1"))
    # Another session saves after this request read revision 1.
    db_session.execute(
        text("UPDATE scenarios SET revision = 2 WHERE scenario_id = 'sc-1'")
    )
    db_session.commit()

    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "expected_revision": 1, "scenario_name": "Mine"},
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "scenario",
    [
        '{"format_version": 2, "scenario_text": [{"vehicle": "car",'
        ' "path": [{"x": 1e999, "y": 0, "z": 0}]}]}',
        '{"format_version": 2, "scenario_text": [], "settings": {"sim_duration": NaN}}',
        '{"scenario_text": [{"vehicle": "car", "path": [{"x": 1e999, "y": 0, "z": 0}]}]}',
    ],
    ids=["format-2-coordinate", "setting", "format-1-coordinate"],
)
def test_non_finite_numbers_are_a_validation_error(scenario_client, scenario):
    body = f'{{"name_of_scenario": "S", "scenario": {scenario}}}'

    response = scenario_client.post(
        "/api/v1/scenarios",
        content=body,
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 422
    assert all("input" not in error for error in response.json()["detail"])


def _create(client, scenario_id, opendrive):
    return client.post(
        "/api/v1/scenarios",
        json={"scenario_id": scenario_id, "name_of_scenario": "S", "file_": opendrive},
    )


def _map_keys(store):
    return [item["path"] for item in obstore.list(store, "maps/").collect()]


def test_the_map_is_stored_once_by_its_hash(scenario_client, db_session, store):
    opendrive = "<OpenDRIVE><header name='shared'/></OpenDRIVE>"
    _create(scenario_client, "sc-1", opendrive)
    _create(scenario_client, "sc-2", opendrive)

    sha256 = hashlib.sha256(opendrive.encode()).hexdigest()
    assert _map_keys(store) == [f"maps/{sha256}.xodr"]
    assert set(db_session.scalars(select(Scenario.map_sha256))) == {sha256}
    assert scenario_client.get("/api/v1/scenarios/sc-2").json()["file_"] == opendrive


def test_a_map_is_deleted_with_its_last_scenario(scenario_client, store):
    _create(scenario_client, "sc-1", "<OpenDRIVE><header name='a'/></OpenDRIVE>")
    _create(scenario_client, "sc-2", "<OpenDRIVE><header name='a'/></OpenDRIVE>")

    scenario_client.delete("/api/v1/scenarios/sc-1")
    assert len(_map_keys(store)) == 1
    scenario_client.delete("/api/v1/scenarios/sc-2")
    assert _map_keys(store) == []


def test_a_replaced_map_is_deleted(scenario_client, store):
    _create(scenario_client, "sc-1", "<OpenDRIVE><header name='old'/></OpenDRIVE>")
    new = "<OpenDRIVE><header name='new'/></OpenDRIVE>"

    scenario_client.patch(
        "/api/v1/scenarios/sc-1", json={"scenario_id": "sc-1", "file_": new}
    )

    assert _map_keys(store) == [f"maps/{hashlib.sha256(new.encode()).hexdigest()}.xodr"]


def test_a_map_of_a_run_is_kept(scenario_client, db_session, store):
    opendrive = "<OpenDRIVE><header name='run'/></OpenDRIVE>"
    _create(scenario_client, "sc-1", opendrive)
    sha256 = hashlib.sha256(opendrive.encode()).hexdigest()
    db_session.add(
        SimulationRun(
            run_id="run-1",
            status="complete",
            map_name="custom",
            scenario_raw="{}",
            params="{}",
            map_sha256=sha256,
        )
    )
    db_session.commit()

    scenario_client.delete("/api/v1/scenarios/sc-1")

    assert _map_keys(store) == [f"maps/{sha256}.xodr"]
