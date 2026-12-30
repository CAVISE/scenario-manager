import hashlib
import json
from datetime import datetime
from uuid import uuid4

import obstore
import pytest
from fastapi import WebSocketDisconnect
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.auth import create_access_token
from app.config import get_settings
from app.maps.files import MapFiles
from app.models import Scenario, ScenarioVersion, SimulationRun, User
from app.repositories.development_user import (
    DEVELOPMENT_USER_LOGIN,
    ensure_development_user_id,
)
from app.repositories.scenario_reader import ScenarioReader
from app.routers import simulation
from app.run_results import write_run_metadata
from app.scenario_format.settings import SimulationSettings
from app.services.simulation import notifications
from app.services.simulation.repository import SimulationRunRepository
from app.storage import get_store


def add_scenario(db_session, **overrides) -> Scenario:
    values = {
        "scenario_id": "sc-1",
        "name_of_scenario": "Scenario One",
        "scenario_text": json.dumps({"key": "val"}),
        "preview": "preview",
        "annotation": "note",
    }
    values.update(overrides)
    if "owner_id" not in values:
        values["owner_id"] = ensure_development_user_id(db_session.connection())

    content = values.pop("scenario_text")
    if content is not None:
        try:
            content = json.loads(content)
        except json.JSONDecodeError:
            pass

    opendrive = values.pop("file_", "<OpenDRIVE></OpenDRIVE>")
    version = ScenarioVersion(
        iid=values.pop("revision", 1),
        content=content,
        preview=values.pop("preview"),
        map=values.pop("map", None),
        map_key=MapFiles(get_store()).save(opendrive)
        if opendrive is not None
        else None,
    )
    scenario = Scenario(**values)
    db_session.add(scenario)
    db_session.flush()

    version.scenario_id = scenario.id
    db_session.add(version)
    db_session.flush()
    scenario.default_version_id = version.id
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


def test_scenario_reads_use_default_version(scenario_client, db_session):
    scenario = add_scenario(db_session, map="Town03")
    first_version_id = db_session.execute(
        select(ScenarioVersion.id).where(ScenarioVersion.scenario_id == scenario.id)
    ).scalar_one()
    content = {"scenario_text": []}
    file_content = "<OpenDRIVE><road name='latest'/></OpenDRIVE>"
    default_version = ScenarioVersion(
        scenario_id=scenario.id,
        iid=2,
        previous_version_id=first_version_id,
        content=content,
        preview="latest-preview",
        map="Town05",
        map_key=MapFiles(get_store()).save(file_content),
    )
    db_session.add(default_version)
    db_session.flush()
    scenario.default_version_id = default_version.id
    db_session.commit()
    add_scenario(db_session, scenario_id="sc-2", revision=3, preview="other-preview")

    response = scenario_client.get("/api/v1/scenarios/sc-1")

    assert response.status_code == 200
    data = response.json()
    assert data["scenario_id"] == "sc-1"
    assert data["name_of_scenario"] == "Scenario One"
    assert data["annotation"] == "note"
    assert data["scenario_text"] == content
    assert data["revision"] == 2
    assert data["default_version_id"] == default_version.id
    assert data["preview"] == "latest-preview"
    assert data["map"] == "Town05"
    assert data["file_"] == file_content

    response = scenario_client.get("/api/v1/scenarios")
    assert response.status_code == 200
    assert {
        item["scenario_id"]: item["preview"] for item in response.json()["items"]
    } == {"sc-1": "latest-preview", "sc-2": "other-preview"}


def test_get_scenario_404_when_missing(scenario_client):
    response = scenario_client.get("/api/v1/scenarios/missing")
    assert response.status_code == 404
    assert response.json()["detail"] == "Scenario not found"


def test_get_scenario_handles_invalid_json_text(scenario_client, db_session):
    add_scenario(db_session, scenario_id="sc-2", scenario_text="not-valid-json")
    response = scenario_client.get("/api/v1/scenarios/sc-2")

    assert response.status_code == 200
    assert response.json()["scenario_text"] == "not-valid-json"


def test_list_scenario_versions_paginates_newest_first(scenario_client, db_session):
    add_scenario(db_session, revision=7)
    add_scenario(db_session, scenario_id="other", revision=9)
    url = "/api/v1/scenarios/sc-1"
    saved = scenario_client.patch(
        url, json={"scenario_id": "sc-1", "expected_revision": 7, "preview": "new"}
    )
    assert saved.status_code == 200

    response = scenario_client.get(f"{url}/versions", params={"limit": 1})
    assert response.status_code == 200
    page = response.json()
    assert (page["total"], page["latest_revision"], page["offset"], page["limit"]) == (
        2,
        8,
        0,
        1,
    )
    (newest,) = page["items"]
    assert newest["number"] == 8
    assert "content" not in newest
    assert "file_" not in newest

    response = scenario_client.get(f"{url}/versions", params={"limit": 1, "offset": 1})
    assert response.status_code == 200
    (older,) = response.json()["items"]
    assert older["number"] == 7
    assert newest["previous_version_id"] == older["id"]


def test_get_scenario_version_returns_saved_snapshot_and_latest_revision(
    scenario_client, db_session
):
    content = {"scenario_text": []}
    add_scenario(
        db_session, revision=3, map="Town03", scenario_text=json.dumps(content)
    )
    add_scenario(db_session, scenario_id="other", revision=8)
    url = "/api/v1/scenarios/sc-1"
    saved = scenario_client.patch(
        url, json={"scenario_id": "sc-1", "expected_revision": 3, "map": "Town05"}
    )
    assert saved.status_code == 200

    response = scenario_client.get(f"{url}/versions/3")
    assert response.status_code == 200
    version = response.json()
    assert version["number"] == 3
    assert version["latest_revision"] == 4
    assert version["content"] == content
    assert version["map"] == "Town03"
    assert version["file_"] == "<OpenDRIVE></OpenDRIVE>"
    assert version["preview"] == "preview"
    assert scenario_client.get(f"{url}/versions/8").status_code == 404
    assert scenario_client.get("/api/v1/scenarios/missing/versions").status_code == 404


def test_create_scenario_success(scenario_client, db_session):
    response = scenario_client.post(
        "/api/v1/scenarios",
        json={"name_of_scenario": "New Scenario", "scenario_id": "sc-new"},
    )

    assert response.status_code == 201
    assert response.json()["status"] == "success"
    assert response.json()["revision"] == 1
    scenario = db_session.scalar(
        select(Scenario).where(Scenario.scenario_id == "sc-new")
    )
    assert scenario.default_version_id is not None
    version = db_session.get(ScenarioVersion, scenario.default_version_id)
    assert version.scenario_id == scenario.id and version.iid == 1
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


@pytest.mark.parametrize(
    ("value", "error"),
    [
        ("bad\x00text", "null character"),
        ("\ud800", "invalid Unicode"),
        (float("inf"), "numbers must be finite"),
    ],
)
def test_create_scenario_rejects_values_jsonb_cannot_store(
    scenario_client, db_session, value, error
):
    response = scenario_client.post(
        "/api/v1/scenarios",
        content=json.dumps(
            {
                "name_of_scenario": "Invalid content",
                "scenario": {"scenario_text": [], "metadata": [{"field": value}]},
            }
        ),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    assert error in response.json()["detail"]
    assert db_session.scalar(select(func.count()).select_from(Scenario)) == 0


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
    opendrive = "<OpenDRIVE></OpenDRIVE>"
    preview = "data:image/png;base64,AA=="
    response = scenario_client.post(
        "/api/v1/scenarios",
        json={
            "name_of_scenario": "Array Scenario",
            "scenario_id": "sc-array",
            "scenario": scenario,
            "map": "Town05",
            "file_": opendrive,
            "preview": preview,
        },
    )

    assert response.status_code == 201
    stored = db_session.scalars(
        select(Scenario).where(Scenario.scenario_id == "sc-array")
    ).one()
    expected = {"scenario_text": scenario}
    development_user = db_session.get(User, stored.owner_id)
    assert development_user.login == DEVELOPMENT_USER_LOGIN
    assert development_user.is_active is False

    version = db_session.scalars(
        select(ScenarioVersion).where(ScenarioVersion.scenario_id == stored.id)
    ).one()
    assert version.iid == response.json()["revision"] == 1
    assert version.content == expected
    assert version.author_id == development_user.id
    assert version.previous_version_id is None
    assert version.map == "Town05"
    assert MapFiles(get_store()).read(version.map_key) == opendrive
    assert version.preview == preview

    update = scenario_client.patch(
        "/api/v1/scenarios/sc-array",
        json={"scenario_id": "sc-array", "expected_revision": 1},
    )
    assert update.status_code == 200
    saved = db_session.get(ScenarioVersion, update.json()["version_id"])
    assert saved.author_id == stored.owner_id == development_user.id
    assert db_session.scalar(select(func.count()).select_from(User)) == 1


def test_create_scenario_stores_map(scenario_client):
    response = scenario_client.post(
        "/api/v1/scenarios",
        json={
            "name_of_scenario": "Mapped Scenario",
            "scenario_id": "sc-mapped",
            "map": "Town05",
        },
    )

    assert response.status_code == 201
    assert scenario_client.get("/api/v1/scenarios/sc-mapped").json()["map"] == "Town05"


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


def test_update_scenario_rejects_invalid_jsonb_without_adding_version(
    scenario_client, db_session
):
    scenario = add_scenario(db_session, scenario_text="{}")
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={
            "scenario_id": "sc-1",
            "expected_revision": 1,
            "scenario": {"scenario_text": [], "bad\x00key": "value"},
        },
    )

    assert response.status_code == 422
    assert "null character" in response.json()["detail"]
    assert db_session.scalars(
        select(ScenarioVersion.iid).where(ScenarioVersion.scenario_id == scenario.id)
    ).all() == [1]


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


def test_two_editors_save_children_of_the_same_version(
    scenario_client, db_session, monkeypatch
):
    scenario = add_scenario(
        db_session, revision=3, scenario_text='{"scenario_text":[]}'
    )
    owner_id = scenario.owner_id
    parent = scenario_client.get("/api/v1/scenarios/sc-1/versions/3").json()
    add_scenario(db_session, scenario_id="other", revision=8)
    users = [
        User(login=login, password_hash="unused", role="operator")
        for login in ("editor_one", "editor_two")
    ]
    db_session.add_all(users)
    db_session.commit()
    for user in users:
        response = scenario_client.post(
            "/api/v1/scenarios/sc-1/access",
            json={"login": user.login, "role": "editor"},
        )
        assert response.status_code == 201
    monkeypatch.setenv("APP_ENVIRONMENT", "development")
    monkeypatch.setenv("AUTH_JWT_SECRET", "a" * 32)
    get_settings.cache_clear()
    url = "/api/v1/scenarios/sc-1"
    requests = [
        (
            {
                "scenario_id": "sc-1",
                "source_version_number": 3,
                "scenario": {
                    "scenario_text": [
                        {"vehicle": "car", "path": [{"x": i, "y": 0, "z": 0}]}
                    ]
                },
                "preview": f"editor-{i}",
            },
            {
                "Authorization": f"Bearer {create_access_token(user)}",
                "Idempotency-Key": str(uuid4()),
            },
        )
        for i, user in enumerate(users, start=1)
    ]
    try:
        saved = [
            scenario_client.patch(url, json=body, headers=headers)
            for body, headers in requests
        ]
        assert [response.status_code for response in saved] == [200, 200]
        assert [response.json()["revision"] for response in saved] == [4, 5]
        assert saved[0].json()["version_id"] != saved[1].json()["version_id"]
        denied = scenario_client.put(
            f"{url}/versions/5/default", headers=requests[1][1]
        )
        assert denied.status_code == 403
        for number, user, (body, headers), response in zip(
            (4, 5), users, requests, saved, strict=True
        ):
            version = scenario_client.get(
                f"{url}/versions/{number}", headers=headers
            ).json()
            assert version["previous_version_id"] == parent["id"]
            assert version["author_id"] == user.id
            assert version["content"] == body["scenario"]
            assert version["preview"] == body["preview"]
            replay = scenario_client.patch(url, json=body, headers=headers)
            assert replay.json() == response.json()
        graph = scenario_client.get(f"{url}/versions", headers=requests[0][1]).json()
        assert graph["total"] == 3
        assert [item["number"] for item in graph["items"]] == [5, 4, 3]
        assert graph["default_version_id"] == saved[0].json()["version_id"]
        default = scenario_client.get(url, headers=requests[0][1]).json()
        assert default["revision"] == 4
        assert default["scenario_text"] == requests[0][0]["scenario"]
        assert default["preview"] == requests[0][0]["preview"]
        assert (
            scenario_client.get(f"{url}/versions/3", headers=requests[0][1]).json()[
                "content"
            ]
            == parent["content"]
        )
        assert db_session.get(Scenario, scenario.id).owner_id == owner_id

        branch_child = scenario_client.patch(
            url,
            json={"scenario_id": "sc-1", "source_version_number": 5},
            headers=requests[1][1] | {"Idempotency-Key": str(uuid4())},
        )
        assert branch_child.status_code == 200
        assert branch_child.json()["revision"] == 6
        branch_version = scenario_client.get(
            f"{url}/versions/6", headers=requests[1][1]
        ).json()
        assert branch_version["previous_version_id"] == saved[1].json()["version_id"]
        assert branch_version["content"] == requests[1][0]["scenario"]
        assert branch_version["default_version_id"] == saved[0].json()["version_id"]
        assert scenario_client.get(url, headers=requests[1][1]).json()["revision"] == 4
        library = scenario_client.get(
            "/api/v1/scenarios", headers=requests[1][1]
        ).json()
        assert (
            next(
                item["preview"]
                for item in library["items"]
                if item["scenario_id"] == "sc-1"
            )
            == requests[0][0]["preview"]
        )

        child = scenario_client.patch(
            url,
            json={"scenario_id": "sc-1", "source_version_number": 4},
            headers=requests[0][1] | {"Idempotency-Key": str(uuid4())},
        )
        assert child.status_code == 200
        assert child.json()["revision"] == 7
        child_version = scenario_client.get(
            f"{url}/versions/7", headers=requests[0][1]
        ).json()
        assert child_version["previous_version_id"] == saved[0].json()["version_id"]
        assert child_version["content"] == requests[0][0]["scenario"]
        assert child_version["preview"] == requests[0][0]["preview"]
        assert child_version["default_version_id"] == child.json()["version_id"]
        assert (
            scenario_client.patch(
                url, json=requests[0][0], headers=requests[0][1]
            ).json()
            == saved[0].json()
        )
        assert scenario_client.get(url, headers=requests[0][1]).json()["revision"] == 7
    finally:
        get_settings.cache_clear()


def test_save_without_source_continues_default_even_if_another_branch_is_newer(
    scenario_client, db_session
):
    add_scenario(db_session, scenario_text='{"scenario_text":[]}')
    url = "/api/v1/scenarios/sc-1"
    first = scenario_client.patch(
        url,
        json={"scenario_id": "sc-1", "source_version_number": 1, "preview": "default"},
    )
    assert first.status_code == 200
    branch = scenario_client.patch(
        url,
        json={"scenario_id": "sc-1", "source_version_number": 1, "preview": "branch"},
    )
    assert branch.status_code == 200
    invalid = scenario_client.patch(
        url, json={"scenario_id": "sc-1", "source_version_number": 100}
    )
    assert invalid.status_code == 404
    assert scenario_client.get(url).json()["revision"] == 2
    assert scenario_client.get(f"{url}/versions").json()["total"] == 3
    stale = {"scenario_id": "sc-1", "expected_revision": 3, "annotation": "x"}
    assert scenario_client.patch(url, json=stale).status_code == 409

    saved = scenario_client.patch(
        url, json={"scenario_id": "sc-1", "expected_revision": 2, "annotation": "note"}
    )
    assert saved.status_code == 200
    assert saved.json()["revision"] == 4
    version = scenario_client.get(f"{url}/versions/4").json()
    assert version["previous_version_id"] == first.json()["version_id"]
    assert version["preview"] == "default"
    assert version["default_version_id"] == saved.json()["version_id"]
    same_line = {
        "scenario_id": "sc-1",
        "expected_revision": 4,
        "source_version_number": 4,
    }
    assert scenario_client.patch(url, json=same_line).json()["revision"] == 5


def test_save_conflicted_draft_keeps_default_and_shared_metadata(
    scenario_client, db_session
):
    add_scenario(db_session, scenario_text='{"scenario_text":[]}')
    url = "/api/v1/scenarios/sc-1"
    winner = scenario_client.patch(
        url,
        json={
            "scenario_id": "sc-1",
            "expected_revision": 1,
            "scenario_name": "Winner's name",
            "annotation": "Winner's description",
        },
    )
    assert winner.status_code == 200
    draft = {
        "scenario_id": "sc-1",
        "source_version_number": 1,
        "scenario_name": "Stale draft name",
        "annotation": "Stale draft description",
        "preview": "draft preview",
    }
    assert (
        scenario_client.patch(url, json={**draft, "expected_revision": 1}).status_code
        == 409
    )

    branch = scenario_client.patch(url, json={**draft, "save_as_branch": True})
    assert branch.status_code == 200
    assert branch.json()["revision"] == 3
    version = scenario_client.get(f"{url}/versions/3").json()
    assert (
        version["previous_version_id"]
        == scenario_client.get(f"{url}/versions/1").json()["id"]
    )
    assert version["preview"] == "draft preview"
    assert version["editor_content"]["format_version"] == 2
    assert version["default_version_id"] == winner.json()["version_id"]
    detail = scenario_client.get(url).json()
    assert detail["name_of_scenario"] == "Winner's name"
    assert detail["annotation"] == "Winner's description"


def test_restore_scenario_appends_copy_of_selected_version(scenario_client, db_session):
    content = {"scenario_text": []}
    scenario = add_scenario(
        db_session,
        revision=3,
        scenario_text=json.dumps(content),
        map="Town03",
        preview="old-preview",
    )
    head = ScenarioVersion(
        scenario_id=scenario.id,
        iid=8,
        content={
            "scenario_text": [{"vehicle": "car", "path": [{"x": 1, "y": 2, "z": 3}]}]
        },
        map="Town05",
        map_key=MapFiles(get_store()).save("<OpenDRIVE><road name='new'/></OpenDRIVE>"),
        preview="new-preview",
    )
    db_session.add(head)
    db_session.flush()
    scenario.default_version_id = head.id
    db_session.commit()

    url = "/api/v1/scenarios/sc-1"
    response = scenario_client.patch(
        url,
        json={
            "scenario_id": "sc-1",
            "expected_revision": 8,
            "source_version_number": 3,
        },
    )
    assert response.status_code == 200
    assert response.json()["revision"] == 9

    original = scenario_client.get(f"{url}/versions/3").json()
    restored = scenario_client.get(f"{url}/versions/9").json()
    assert restored["id"] == response.json()["version_id"]
    assert restored["previous_version_id"] == original["id"]
    assert original["content"] == restored["content"] == content
    assert original["map"] == restored["map"] == "Town03"
    assert original["file_"] == restored["file_"] == "<OpenDRIVE></OpenDRIVE>"
    assert original["preview"] == restored["preview"] == "old-preview"
    assert scenario_client.get(f"{url}/versions/8").json()["preview"] == "new-preview"


def test_set_default_version_preserves_history_and_continues_selected_version(
    scenario_client, db_session
):
    add_scenario(db_session, scenario_id="other")
    scenario = add_scenario(db_session, revision=3, preview="original")
    original_id = scenario.default_version_id
    url = "/api/v1/scenarios/sc-1"
    save = {"scenario_id": "sc-1", "preview": "new"}
    assert scenario_client.patch(url, json=save).json()["revision"] == 4
    before = scenario_client.get(f"{url}/versions").json()

    for _ in range(2):
        response = scenario_client.put(f"{url}/versions/3/default")
        assert response.status_code == 204
        assert response.content == b""
    after = scenario_client.get(f"{url}/versions").json()
    assert after == {**before, "default_version_id": original_id}
    detail = scenario_client.get(url).json()
    assert detail["revision"] == 3
    assert detail["preview"] == "original"
    assert ScenarioReader(db_session, MapFiles(get_store())).get("sc-1").revision == 3

    saved = scenario_client.patch(url, json={**save, "expected_revision": 3})
    assert saved.json()["revision"] == 5
    child = scenario_client.get(f"{url}/versions/5").json()
    assert child["previous_version_id"] == original_id
    assert child["default_version_id"] == child["id"]


def test_set_default_version_rejects_invalid_targets(scenario_client, db_session):
    add_scenario(db_session)
    add_scenario(db_session, scenario_id="other", revision=2)
    url = "/api/v1/scenarios/sc-1"
    assert scenario_client.put(f"{url}/versions/0/default").status_code == 422
    assert scenario_client.put(f"{url}/versions/2/default").status_code == 404
    assert scenario_client.get(url).json()["revision"] == 1
    assert scenario_client.delete(url).status_code == 200
    assert scenario_client.put(f"{url}/versions/1/default").status_code == 404


def test_restore_scenario_rejects_source_from_another_scenario(
    scenario_client, db_session
):
    add_scenario(db_session)
    add_scenario(db_session, scenario_id="other", revision=3)
    url = "/api/v1/scenarios/sc-1"
    restore = {"scenario_id": "sc-1", "source_version_number": 3}

    response = scenario_client.patch(url, json=restore)
    assert response.status_code == 404
    assert scenario_client.get(f"{url}/versions").json()["total"] == 1


def test_retry_returns_original_saved_version_after_later_save(
    scenario_client, db_session
):
    add_scenario(db_session)
    url = "/api/v1/scenarios/sc-1"
    headers = {"Idempotency-Key": str(uuid4())}
    body = {"scenario_id": "sc-1", "expected_revision": 1, "preview": "updated"}

    first = scenario_client.patch(url, json=body, headers=headers)
    assert first.status_code == 200
    assert first.json()["revision"] == 2
    later = scenario_client.patch(
        url, json={**body, "expected_revision": 2, "preview": "later"}
    )
    assert later.status_code == 200
    assert later.json()["revision"] == 3

    replay = scenario_client.patch(url, json=body, headers=headers)
    assert replay.status_code == 200
    assert replay.json() == first.json()

    reused = scenario_client.patch(url, json={**body, "preview": None}, headers=headers)
    assert reused.status_code == 409
    assert reused.json()["detail"] == "Idempotency-Key was used for another save"
    versions = scenario_client.get(f"{url}/versions").json()
    assert [version["number"] for version in versions["items"]] == [3, 2, 1]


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
    old_preview = "data:image/png;base64,old-preview"
    old_updated_at = datetime(2020, 1, 1)
    scenario = add_scenario(
        db_session, map="Town05", preview=old_preview, updated_at=old_updated_at
    )
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "preview": None},
    )

    assert response.status_code == 200
    assert response.json()["revision"] == 2
    db_session.expire_all()
    assert scenario.updated_at > old_updated_at
    first, second = db_session.scalars(
        select(ScenarioVersion)
        .where(ScenarioVersion.scenario_id == scenario.id)
        .order_by(ScenarioVersion.iid)
    ).all()
    assert (first.iid, second.iid) == (1, 2)
    assert second.previous_version_id == first.id
    assert first.preview == old_preview
    assert second.preview is None
    assert second.content == first.content == {"key": "val"}
    assert second.map == first.map == "Town05"
    assert first.map_key == second.map_key
    assert MapFiles(get_store()).read(first.map_key) == "<OpenDRIVE></OpenDRIVE>"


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
    assert scenario_client.get("/api/v1/scenarios/sc-1").json()["map"] == "Town01"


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
    assert scenario_client.get("/api/v1/scenarios/sc-1").json()["map"] == "Town03"


def test_update_scenario_allows_map_change_when_scene_is_omitted(
    scenario_client, db_session
):
    add_scenario(db_session, map="Town03", scenario_text=json.dumps(_A_CAR_ON_TOWN03))
    response = scenario_client.patch(
        "/api/v1/scenarios/sc-1",
        json={"scenario_id": "sc-1", "map": "Town01"},
    )

    assert response.status_code == 200
    assert scenario_client.get("/api/v1/scenarios/sc-1").json()["map"] == "Town01"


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
    assert (
        scenario_client.get("/api/v1/scenarios/sc-1").json()["scenario_text"]
        == _A_CAR_ON_TOWN03
    )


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
    assert scenario_client.get("/api/v1/scenarios/sc-1").json()["scenario_text"] == {
        "scenario_text": []
    }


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
    assert scenario_client.get("/api/v1/scenarios/sc-1").json()["map"] == "Town01"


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
    assert scenario_client.get("/api/v1/scenarios/sc-1").json()["map"] == "Town03"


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


def test_delete_scenario_archives_it_and_preserves_versions(
    scenario_client, db_session
):
    content = {"scenario_text": []}
    scenario = add_scenario(db_session, scenario_text=json.dumps(content))
    scenario_id = scenario.id
    url = "/api/v1/scenarios/sc-1"

    response = scenario_client.delete(url)

    assert response.status_code == 200
    assert response.json()["status"] == "success"
    db_session.expire_all()
    archived = db_session.get(Scenario, scenario_id)
    assert archived is not None
    assert archived.is_archived is True
    saved_version = db_session.scalars(
        select(ScenarioVersion).where(ScenarioVersion.scenario_id == scenario_id)
    ).one()
    assert saved_version.content == content

    page = scenario_client.get("/api/v1/scenarios").json()
    assert page["items"] == []
    assert page["total"] == 0
    assert scenario_client.get(url).status_code == 404
    assert scenario_client.get(f"{url}/versions").status_code == 404
    assert scenario_client.get(f"{url}/versions/1").status_code == 404
    assert scenario_client.patch(url, json={"scenario_id": "sc-1"}).status_code == 404
    assert scenario_client.delete(url).status_code == 404


def test_delete_scenario_404_when_missing(scenario_client):
    response = scenario_client.delete("/api/v1/scenarios/missing")
    assert response.status_code == 404
    assert response.json()["detail"] == "Scenario not found"


CAR_GROUP = {"vehicle": "car", "path": [{"x": 1, "y": 2, "z": 0}]}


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
    stored = ScenarioReader(db_session, MapFiles(get_store())).get("sc-1").blob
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
    assert (
        "map_offsets"
        not in ScenarioReader(db_session, MapFiles(get_store())).get("sc-1").blob
    )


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
    assert (
        "map_offsets"
        not in ScenarioReader(db_session, MapFiles(get_store())).get("sc-1").blob
    )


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
    assert (
        "map_offsets"
        not in ScenarioReader(db_session, MapFiles(get_store())).get("sc-1").blob
    )


def test_a_save_on_the_same_map_keeps_the_stored_map_offsets(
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
        json={
            "scenario_id": "sc-1",
            "map": "Town01",
            "scenario": {"format_version": 2, "scenario_text": [CAR_GROUP]},
        },
    )

    assert response.status_code == 200
    offsets = (
        ScenarioReader(db_session, MapFiles(get_store()))
        .get("sc-1")
        .blob["map_offsets"]
    )
    assert offsets == {"x": 10, "y": 20}


def test_group_with_an_unhashable_vehicle_is_a_validation_error(scenario_client):
    response = scenario_client.post(
        "/api/v1/scenarios",
        json={"name_of_scenario": "S", "scenario": [{"vehicle": ["car"], "path": []}]},
    )

    assert response.status_code == 422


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

    key = f"maps/{hashlib.sha256(opendrive.encode()).hexdigest()}.xodr"
    assert _map_keys(store) == [key]
    assert set(db_session.scalars(select(ScenarioVersion.map_key))) == {key}
    assert scenario_client.get("/api/v1/scenarios/sc-2").json()["file_"] == opendrive


@pytest.mark.parametrize(("status", "kept"), [("queued", True), ("complete", False)])
def test_unused_maps_are_deleted(scenario_client, db_session, store, status, kept):
    _create(scenario_client, "sc-1", "<OpenDRIVE><header name='kept'/></OpenDRIVE>")
    maps = MapFiles(store)
    run_key = maps.save("<OpenDRIVE><header name='run'/></OpenDRIVE>")
    maps.save("<OpenDRIVE><header name='old'/></OpenDRIVE>")
    archived_key = db_session.scalar(select(ScenarioVersion.map_key))
    db_session.add(
        SimulationRun(
            run_id="run-1",
            status=status,
            map_name="custom",
            scenario_raw="{}",
            params="{}",
            map_key=run_key,
        )
    )
    db_session.commit()
    scenario_client.delete("/api/v1/scenarios/sc-1")

    MapFiles(store).delete_unused(db_session)

    assert set(_map_keys(store)) == {archived_key} | ({run_key} if kept else set())


@pytest.fixture
def scenario_users(scenario_client, db_session, monkeypatch):
    monkeypatch.setenv("APP_ENVIRONMENT", "development")
    monkeypatch.setenv("AUTH_JWT_SECRET", "a" * 32)
    get_settings.cache_clear()
    try:
        users = [
            User(login=login, password_hash="unused", role=role)
            for login, role in (
                ("owner", "operator"),
                ("guest", "viewer"),
                ("other", "admin"),
            )
        ]
        db_session.add_all(users)
        db_session.commit()
        owner, guest, other = (
            {"Authorization": f"Bearer {create_access_token(user)}"} for user in users
        )
        response = scenario_client.post(
            "/api/v1/scenarios",
            headers=owner,
            json={"scenario_id": "shared", "name_of_scenario": "Shared"},
        )
        assert response.status_code == 201
        yield owner, guest, other
    finally:
        get_settings.cache_clear()


def test_private_scenario_hidden_even_from_another_admin(
    scenario_client, scenario_users
):
    client = scenario_client
    owner, _, other = scenario_users
    url = "/api/v1/scenarios/shared"
    assert client.get(url, headers=owner).json()["role"] == "owner"
    assert client.get(f"{url}/access").status_code == 401
    assert client.get("/api/v1/scenarios", headers=other).json()["total"] == 0
    for path in (url, f"{url}/access", f"{url}/versions", f"{url}/versions/1"):
        assert client.get(path, headers=other).status_code == 404
    assert client.delete(url, headers=other).status_code == 404
    save = {"scenario_id": "shared"}
    assert client.patch(url, headers=other, json=save).status_code == 404


@pytest.fixture
def runnable_scenario(scenario_client, scenario_users):
    owner, _, _ = scenario_users
    url = "/api/v1/scenarios/shared"
    car = {"x": 1, "y": 2, "z": 0, "points": [{"x": 5, "y": 6, "z": 0}]}
    body = {
        "scenario_id": "shared",
        "map": "Town05",
        "scenario": [{"vehicle": "car", "path": [car]}],
    }
    saved = scenario_client.patch(url, headers=owner, json=body)
    assert saved.status_code == 200
    return url, saved.json()["revision"]


@pytest.mark.parametrize("path", ["configs/opencda/config", "configs.zip"])
def test_config_download_requires_read_access(
    scenario_client, scenario_users, runnable_scenario, path
):
    client = scenario_client
    owner, guest, other = scenario_users
    url, revision = runnable_scenario
    download = f"{url}/{path}"
    assert client.get(download).status_code == 401
    assert client.get(download, headers=other).status_code == 404

    grant = {"login": "guest", "role": "reader"}
    reader = client.post(f"{url}/access", headers=owner, json=grant)
    assert reader.status_code == 201
    assert client.get(download, headers=guest).status_code == 200
    participant = f"{url}/access/{reader.json()['user_id']}"
    assert client.delete(participant, headers=owner).status_code == 204
    revoked = client.get(download, headers=guest, params={"revision": revision})
    assert revoked.status_code == 404


@pytest.mark.parametrize("login", ["guest", "other"])
def test_saved_run_requires_scenario_edit_access(
    scenario_client, scenario_users, runnable_scenario, run_output, login
):
    client = scenario_client
    owner, guest, other = scenario_users
    user = guest if login == "guest" else other
    url, revision = runnable_scenario
    run = f"{url}/runs"
    body = {"revision": revision}
    assert client.post(run, json=body).status_code == 401
    assert client.post(run, headers=user, json=body).status_code == 404

    grant = {"login": login, "role": "reader"}
    reader = client.post(f"{url}/access", headers=owner, json=grant)
    assert reader.status_code == 201
    assert client.post(run, headers=user, json=body).status_code == 403
    assert not any(run_output.iterdir())

    participant = f"{url}/access/{reader.json()['user_id']}"
    promote = {"role": "editor"}
    assert client.patch(participant, headers=owner, json=promote).status_code == 204
    assert client.post(run, headers=user, json=body).status_code == 202
    assert client.delete(participant, headers=owner).status_code == 204
    assert client.post(run, headers=user, json=body).status_code == 404
    assert client.post(run, headers=owner, json=body).status_code == 202


@pytest.fixture
def shared_run(run_output, db_session, monkeypatch, request, run_files):
    source = getattr(request, "param", "both")
    sessions = sessionmaker(bind=db_session.get_bind())
    monkeypatch.setattr(
        simulation, "_run_repository", SimulationRunRepository(sessions)
    )
    monkeypatch.setattr(notifications, "SessionLocal", sessions)
    if source != "metadata":
        db_session.add(
            SimulationRun(
                run_id="run",
                scenario_id="shared",
                map_name="Town05",
                status="complete",
                scenario_raw="{}",
                params="{}",
            )
        )
        db_session.commit()
    metadata = {"outcome": "complete"}
    if source != "database":
        metadata["scenario_id"] = "shared"
    write_run_metadata("run", metadata)
    (run_output / "run" / "plot.png").write_bytes(b"plot")
    run_files.upload(run_output / "run")


@pytest.mark.parametrize("shared_run", ["database", "metadata", "both"], indirect=True)
def test_scenario_results_require_read_access(
    scenario_client, scenario_users, shared_run
):
    client = scenario_client
    owner, guest, other = scenario_users
    access = "/api/v1/scenarios/shared/access"
    paths = (
        "/api/results/run",
        "/api/results/run/files/plot.png",
        "/api/v1/runs/run",
        "/api/v1/runs/run/details",
    )

    def check_results(headers, allowed):
        for path in ("/api/results", "/api/v1/runs"):
            response = client.get(path, headers=headers)
            assert response.status_code == 200
            assert [r["run_id"] for r in response.json()] == (
                ["run"] if allowed else []
            )
        for path in paths:
            response = client.get(path, headers=headers)
            assert response.status_code == (200 if allowed else 404), path

    assert client.get("/api/results/run/files/plot.png").status_code == 401
    check_results(other, False)
    check_results(owner, True)
    grant = {"login": "guest", "role": "reader"}
    reader = client.post(access, headers=owner, json=grant)
    assert reader.status_code == 201
    participant = f"{access}/{reader.json()['user_id']}"
    check_results(guest, True)
    promote = {"role": "editor"}
    assert client.patch(participant, headers=owner, json=promote).status_code == 204
    check_results(guest, True)
    assert client.delete(participant, headers=owner).status_code == 204
    check_results(guest, False)
    assert client.delete("/api/v1/scenarios/shared", headers=owner).status_code == 200
    check_results(owner, False)


def test_result_history_filters_scenarios_and_preserves_unlinked_runs(
    scenario_client, scenario_users, run_output, run_files
):
    owner, _, other = scenario_users
    write_run_metadata("private", {"outcome": "partial", "scenario_id": "shared"})
    write_run_metadata("missing", {"outcome": "complete", "scenario_id": "missing"})
    write_run_metadata(
        "demo", {"outcome": "complete", "is_demo": True, "scenario_id": "demo-town01"}
    )
    (run_output / "legacy").mkdir()
    (run_output / "legacy" / "plot.png").write_bytes(b"legacy")
    run_files.upload(run_output / "legacy")
    for path in ("/api/results", "/api/v1/runs"):
        visible = scenario_client.get(path, headers=owner).json()
        assert {run["run_id"] for run in visible} == {"private", "demo", "legacy"}
        visible = scenario_client.get(path, headers=other).json()
        assert {run["run_id"] for run in visible} == {"demo", "legacy"}
    file = scenario_client.get("/api/results/legacy/files/plot.png", headers=other)
    assert file.content == b"legacy"
    assert scenario_client.get("/api/results/demo", headers=other).status_code == 200
    assert scenario_client.get("/api/results/missing", headers=owner).status_code == 404


def test_run_subscription_loses_access_on_revocation(
    scenario_client, scenario_users, shared_run
):
    owner, guest, other = scenario_users
    path = "/api/v1/ws/runs/run"
    with scenario_client.websocket_connect(path, headers=other) as ws:
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1008

    access = "/api/v1/scenarios/shared/access"
    grant = {"login": "guest", "role": "reader"}
    reader = scenario_client.post(access, headers=owner, json=grant)
    assert reader.status_code == 201
    participant = f"{access}/{reader.json()['user_id']}"
    with scenario_client.websocket_connect(path, headers=guest) as ws:
        assert ws.receive_json()["scenario_id"] == "shared"
        assert scenario_client.delete(participant, headers=owner).status_code == 204
        simulation._broadcast_state()
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
        assert closed.value.code == 1008


@pytest.mark.parametrize("role", ["reader", "editor"])
def test_only_owner_can_select_default_version(scenario_client, scenario_users, role):
    client = scenario_client
    owner, guest, other = scenario_users
    url = "/api/v1/scenarios/shared"
    grant = {"login": "guest", "role": role}
    assert client.post(f"{url}/access", headers=owner, json=grant).status_code == 201
    save = {"scenario_id": "shared", "preview": "second"}
    author = guest if role == "editor" else owner
    assert client.patch(url, headers=author, json=save).json()["revision"] == 2

    switch = f"{url}/versions/1/default"
    assert client.put(switch).status_code == 401
    assert client.put(switch, headers=other).status_code == 404
    assert client.put(switch, headers=guest).status_code == 403
    assert client.get(url, headers=guest).json()["revision"] == 2
    assert client.put(switch, headers=owner).status_code == 204
    assert client.get(url, headers=guest).json()["revision"] == 1


def test_grant_scenario_access_validation(scenario_client, scenario_users, db_session):
    client = scenario_client
    owner, _, _ = scenario_users
    url = "/api/v1/scenarios/shared"
    access = f"{url}/access"
    db_session.add(User(login="inactive", password_hash="unused", is_active=False))
    db_session.commit()
    grant = {"login": "guest", "role": "reader"}
    for change, code in (
        ({"login": "owner"}, 409),
        ({"login": "missing"}, 404),
        ({"login": "inactive"}, 404),
        ({"role": "owner"}, 422),
    ):
        result = client.post(access, headers=owner, json=grant | change)
        assert result.status_code == code
    result = client.post(access, headers=owner, json=grant)
    assert result.status_code == 201
    assert client.get(access, headers=owner).json() == [result.json()]
    assert client.post(access, headers=owner, json=grant).status_code == 409
    assert client.delete(url, headers=owner).status_code == 200
    assert client.get(access, headers=owner).status_code == 404


def test_reader_promotion_demotion_and_revocation(scenario_client, scenario_users):
    client = scenario_client
    owner, guest, _ = scenario_users
    url = "/api/v1/scenarios/shared"
    access = f"{url}/access"
    grant = {"login": "guest", "role": "reader"}
    result = client.post(access, headers=owner, json=grant)
    participant = f"{access}/{result.json()['user_id']}"
    save = {"scenario_id": "shared", "scenario_name": "Shared"}
    assert client.get(url, headers=guest).json()["role"] == "reader"
    assert client.get(f"{url}/versions", headers=guest).json()["total"] == 1
    assert client.get(f"{url}/versions/1", headers=guest).status_code == 200
    assert client.patch(url, headers=guest, json=save).status_code == 403
    promote = {"role": "editor"}
    assert client.patch(participant, headers=guest, json=promote).status_code == 403
    assert client.patch(participant, headers=owner, json=promote).status_code == 204
    assert client.get(access, headers=guest).status_code == 403
    assert client.post(access, headers=guest, json=grant).status_code == 403
    assert client.delete(participant, headers=guest).status_code == 403
    assert client.delete(url, headers=guest).status_code == 403
    rename = save | {"scenario_name": "Changed"}
    assert client.patch(url, headers=guest, json=rename).status_code == 403
    retry = guest | {"Idempotency-Key": str(uuid4())}
    assert client.patch(url, headers=retry, json=save).json()["revision"] == 2
    demote = {"role": "reader"}
    assert client.patch(participant, headers=owner, json=demote).status_code == 204
    assert client.patch(url, headers=retry, json=save).status_code == 403
    assert client.delete(participant, headers=owner).status_code == 204
    assert client.patch(url, headers=retry, json=save).status_code == 404
    assert client.get(f"{url}/versions/2", headers=guest).status_code == 404
    assert client.get(access, headers=owner).json() == []


def test_participant_roles_are_scoped_to_one_scenario(scenario_client, scenario_users):
    client = scenario_client
    owner, guest, other = scenario_users
    url = "/api/v1/scenarios"
    body = {"scenario_id": "second", "name_of_scenario": "Second"}
    assert client.post(url, headers=other, json=body).status_code == 201
    grant = {"login": "guest", "role": "reader"}
    reader = client.post(f"{url}/shared/access", headers=owner, json=grant)
    page = client.get(url, headers=guest, params={"limit": 1}).json()
    assert page["total"] == 1 and page["items"][0]["role"] == "reader"
    editor = grant | {"role": "editor"}
    assert (
        client.post(f"{url}/second/access", headers=other, json=editor).status_code
        == 201
    )
    assert client.get(f"{url}/shared", headers=guest).json()["role"] == "reader"
    assert client.get(f"{url}/second", headers=guest).json()["role"] == "editor"
    participant = f"{url}/shared/access/{reader.json()['user_id']}"
    assert client.delete(participant, headers=owner).status_code == 204
    assert client.get(f"{url}/shared", headers=guest).status_code == 404
    assert client.get(f"{url}/second", headers=guest).json()["role"] == "editor"
