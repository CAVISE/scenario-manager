import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.auth import AuthenticatedUser, get_current_user
from app.config import get_settings
from app.database import get_session
from app.models import Base, Scenario, ScenarioVersion, User
from app.routers.scenarios import router


@pytest.fixture
def postgres_database():
    database_url = os.environ.get("SCENARIO_TEST_POSTGRES_URL")
    if not database_url:
        pytest.skip(
            "Set SCENARIO_TEST_POSTGRES_URL to run PostgreSQL concurrency tests"
        )

    engine = create_engine(database_url)
    schema = f"scenario_versions_{uuid4().hex}"
    with engine.begin() as connection:
        connection.execute(CreateSchema(schema))
    isolated_url = make_url(database_url).update_query_dict(
        {"options": f"-csearch_path={schema}"}
    )
    isolated_engine = create_engine(isolated_url)
    try:
        yield isolated_engine, isolated_url
    finally:
        isolated_engine.dispose()
        with engine.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        engine.dispose()


@pytest.fixture
def postgres_scenario_app(postgres_database):
    isolated_engine, _ = postgres_database
    Base.metadata.create_all(isolated_engine)
    with Session(isolated_engine) as session:
        session.add_all(
            [
                User(id=1, login="editor_one", password_hash="unused", role="operator"),
                User(id=2, login="editor_two", password_hash="unused", role="operator"),
            ]
        )
        session.commit()

    app = FastAPI()
    app.include_router(router, prefix="/api")

    def session_dependency():
        with Session(isolated_engine) as session:
            yield session

    def current_user(request: Request):
        user_id = int(request.headers.get("X-Test-User", "1"))
        return AuthenticatedUser(id=user_id, login=f"editor_{user_id}", role="operator")

    app.dependency_overrides[get_session] = session_dependency
    app.dependency_overrides[get_current_user] = current_user
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/scenarios",
            json={
                "scenario_id": "shared",
                "name_of_scenario": "Shared",
                "scenario": {"scenario_text": []},
            },
        )
        assert response.status_code == 201
        response = client.post(
            "/api/v1/scenarios/shared/access",
            json={"login": "editor_two", "role": "editor"},
        )
        assert response.status_code == 201
    return app, isolated_engine


def test_postgres_migration_preserves_content_and_default(
    postgres_database, monkeypatch
):
    engine, url = postgres_database
    settings = get_settings().model_copy(
        update={
            "app_environment": "development",
            "auth_bootstrap_admin_login": None,
            "auth_bootstrap_admin_password": None,
        }
    )
    monkeypatch.setattr("app.config.get_settings", lambda: settings)
    config = Config("alembic.ini")
    config.set_main_option(
        "sqlalchemy.url", url.render_as_string(hide_password=False).replace("%", "%%")
    )
    command.upgrade(config, "20261107_01")
    original = '{"scenario_text":[],"precise":12345678901234567890.123456789}'
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO scenarios (id, scenario_id, name_of_scenario, revision, scenario_text) "
                "VALUES (41, 'legacy', 'Legacy', 7, :content)"
            ),
            {"content": original},
        )
    command.upgrade(config, "head")
    with engine.connect() as connection:
        result = connection.execute(
            text(
                "SELECT s.id, s.scenario_id, s.owner_id, s.default_version_id, "
                "v.id AS version_id, v.iid, v.content = CAST(:content AS JSONB) AS matches "
                "FROM scenarios s JOIN scenario_versions v ON v.scenario_id = s.id"
            ),
            {"content": original},
        ).one()
        assert result.id == 41 and result.scenario_id == "legacy"
        assert result.owner_id is not None
        assert result.default_version_id == result.version_id
        assert result.iid == 7 and result.matches


@pytest.mark.parametrize("mode", ["branch", "retry", "expected_revision"])
def test_concurrent_scenario_saves(postgres_scenario_app, mode):
    app, engine = postgres_scenario_app
    barrier = Barrier(2)
    retry_key = str(uuid4())
    with Session(engine) as session:
        scenario = session.scalar(select(Scenario))
        parent_id = scenario.default_version_id

    def save(user_id):
        body = {"scenario_id": "shared", "preview": f"editor-{user_id}"}
        if mode == "expected_revision":
            body["expected_revision"] = 1
        else:
            body["source_version_number"] = 1
        headers = {
            "X-Test-User": str(user_id),
            "Idempotency-Key": retry_key if mode == "retry" else str(uuid4()),
        }
        with TestClient(app) as client:
            barrier.wait(timeout=10)
            return client.patch("/api/v1/scenarios/shared", json=body, headers=headers)

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(save, 1)
        second = executor.submit(save, 1 if mode == "retry" else 2)
        responses = [first.result(timeout=30), second.result(timeout=30)]

    expected_statuses = [200, 409] if mode == "expected_revision" else [200, 200]
    assert sorted(response.status_code for response in responses) == expected_statuses
    with Session(engine) as session:
        versions = session.scalars(
            select(ScenarioVersion).order_by(ScenarioVersion.iid)
        ).all()
        scenario = session.scalar(select(Scenario))
        assert versions[0].id == parent_id
        assert versions[0].content == {"scenario_text": []}
        assert scenario.default_version_id == versions[1].id
        if mode == "branch":
            assert [version.iid for version in versions] == [1, 2, 3]
            assert {version.previous_version_id for version in versions[1:]} == {
                parent_id
            }
            assert {version.author_id for version in versions[1:]} == {1, 2}
            assert {version.preview for version in versions[1:]} == {
                "editor-1",
                "editor-2",
            }
        else:
            assert len(versions) == 2
        if mode == "retry":
            assert responses[0].json() == responses[1].json()

    with TestClient(app) as client:
        default = client.get("/api/v1/scenarios/shared").json()
        graph = client.get("/api/v1/scenarios/shared/versions").json()
        assert default["revision"] == 2
        assert default["default_version_id"] == graph["default_version_id"]
        assert default["preview"] == versions[1].preview


def test_version_and_default_foreign_keys(postgres_scenario_app):
    app, engine = postgres_scenario_app
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/scenarios",
            json={"scenario_id": "other", "name_of_scenario": "Other"},
        )
        assert response.status_code == 201
    with Session(engine) as session:
        shared = session.scalar(
            select(Scenario).where(Scenario.scenario_id == "shared")
        )
        other = session.scalar(select(Scenario).where(Scenario.scenario_id == "other"))
        shared_id = shared.id
        other_default_id = other.default_version_id

    invalid_versions = [
        {"scenario_id": shared_id + 1000, "iid": 2},
        {"scenario_id": shared_id, "iid": 1},
        {"scenario_id": shared_id, "iid": 2, "previous_version_id": other_default_id},
    ]
    for fields in invalid_versions:
        with pytest.raises(IntegrityError):
            with Session(engine) as session:
                session.add(ScenarioVersion(**fields, content={}))
                session.commit()

    with pytest.raises(IntegrityError):
        with Session(engine) as session:
            shared = session.get(Scenario, shared_id)
            shared.default_version_id = other_default_id
            session.commit()
