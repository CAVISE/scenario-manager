import json

import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import create_engine, inspect, text

from app.config import get_settings
from app.maps.files import MapFiles
from app.repositories.development_user import DEVELOPMENT_USER_LOGIN
from app.security import verify_password


def test_alembic_upgrade_creates_scenarios_table(tmp_path):
    database_path = tmp_path / "migration.db"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path.as_posix()}")

    command.upgrade(config, "head")

    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    inspector = inspect(engine)
    assert "scenarios" in inspector.get_table_names()
    assert "alembic_version" in inspector.get_table_names()
    scenario_columns = {
        column["name"]: column for column in inspector.get_columns("scenarios")
    }
    assert set(scenario_columns) == {
        "id",
        "scenario_id",
        "name_of_scenario",
        "annotation",
        "created_at",
        "updated_at",
        "owner_id",
        "default_version_id",
        "is_archived",
    }
    assert inspector.get_pk_constraint("scenario_access")["constrained_columns"] == [
        "scenario_id",
        "user_id",
    ]
    assert {
        fk["referred_table"] for fk in inspector.get_foreign_keys("scenario_access")
    } == {"users", "scenarios"}
    assert scenario_columns["owner_id"]["nullable"] is False
    assert any(
        key["constrained_columns"] == ["id", "default_version_id"]
        and key["referred_table"] == "scenario_versions"
        and key["referred_columns"] == ["scenario_id", "id"]
        for key in inspector.get_foreign_keys("scenarios")
    )
    assert any(
        key["constrained_columns"] == ["owner_id"]
        and key["referred_table"] == "users"
        and key["referred_columns"] == ["id"]
        for key in inspector.get_foreign_keys("scenarios")
    )
    assert "scenario_versions" in inspector.get_table_names()
    assert "users" in inspector.get_table_names()
    assert "run_files" in inspector.get_table_names()
    engine.dispose()


@pytest.mark.parametrize("bootstrap_admin", ["existing", "new", None])
def test_migration_preserves_and_reports_legacy_content(
    tmp_path, capsys, monkeypatch, bootstrap_admin
):
    password = "migration-test-password"
    settings = get_settings().model_copy(
        update={
            "app_environment": "development",
            "auth_bootstrap_admin_login": "Legacy_Admin" if bootstrap_admin else None,
            "auth_bootstrap_admin_password": SecretStr(password)
            if bootstrap_admin
            else None,
        }
    )
    monkeypatch.setattr("app.config.get_settings", lambda: settings)
    database_url = f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", database_url)
    command.upgrade(config, "20261107_01")

    original = {
        41: '{"scenario_text":[],"scenario_text":[{"vehicle":"car","path":[]}]}',
        42: '{"scenario_text":"not-a-list"}',
        43: '{"unfinished":',
    }
    engine = create_engine(database_url)
    with engine.begin() as connection:
        if bootstrap_admin == "existing":
            connection.execute(
                text(
                    "INSERT INTO users (id, login, password_hash, role) "
                    "VALUES (23, 'legacy_admin', 'existing_hash', 'admin')"
                )
            )
        connection.execute(
            text(
                """
                INSERT INTO scenarios (id, scenario_id, name_of_scenario, revision, scenario_text)
                VALUES (:id, :scenario_id, 'Legacy', :revision, :content)
                """
            ),
            [
                {
                    "id": row_id,
                    "scenario_id": f"old-{row_id}",
                    "revision": 7 if row_id == 41 else 1,
                    "content": raw,
                }
                for row_id, raw in original.items()
            ],
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        versions = connection.execute(
            text(
                """
                SELECT s.id, s.scenario_id, s.owner_id, s.default_version_id,
                    v.id AS version_id, v.author_id,
                    v.iid, v.content, v.legacy_scenario_text
                FROM scenarios s JOIN scenario_versions v ON v.scenario_id = s.id
                ORDER BY s.id
                """
            )
        ).all()
        owner = connection.execute(
            text("SELECT id, login, password_hash, role, is_active FROM users")
        ).one()
    engine.dispose()
    assert all(row.owner_id == owner.id and row.author_id is None for row in versions)
    assert all(row.default_version_id == row.version_id for row in versions)
    if bootstrap_admin is None:
        assert owner.login == DEVELOPMENT_USER_LOGIN and not owner.is_active
    else:
        assert owner.login == "legacy_admin" and owner.role == "admin"
        if bootstrap_admin == "existing":
            assert owner.id == 23 and owner.password_hash == "existing_hash"
        else:
            assert verify_password(password, owner.password_hash)
    assert [
        (
            row.id,
            row.scenario_id,
            row.iid,
            json.loads(row.content),
            row.legacy_scenario_text,
        )
        for row in versions
    ] == [
        (41, "old-41", 7, json.loads(original[41]), original[41]),
        (42, "old-42", 1, json.loads(original[42]), None),
        (43, "old-43", 1, original[43], None),
    ]
    report = capsys.readouterr().err
    assert "id=41 scenario_id='old-41'" in report
    assert "Duplicate JSON keys" in report
    assert "id=42 scenario_id='old-42'" in report
    assert "Scenario content must contain a list of groups" in report
    assert "id=43 scenario_id='old-43'" in report
    assert "migrated=3, records_with_issues=3" in report


def test_migrations_have_a_single_head():
    from alembic.script import ScriptDirectory

    heads = ScriptDirectory.from_config(Config("alembic.ini")).get_heads()

    assert len(heads) == 1


def test_saved_maps_move_to_storage_and_back(tmp_path, store):
    url = f"sqlite:///{(tmp_path / 'migration.db').as_posix()}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "20261219_01")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO scenarios (scenario_id, name_of_scenario, revision, file_)"
                " VALUES ('sc-1', 'S', 1, '<OpenDRIVE/>'), ('sc-2', 'S', 1, NULL)"
            )
        )

    command.upgrade(config, "20261220_01")
    with engine.connect() as connection:
        key, empty = connection.execute(
            text("SELECT map_key FROM scenarios ORDER BY scenario_id")
        ).scalars()
    command.downgrade(config, "20261219_01")
    with engine.connect() as connection:
        maps = connection.execute(
            text("SELECT file_ FROM scenarios ORDER BY scenario_id")
        ).scalars()

    assert MapFiles(store).read(key) == "<OpenDRIVE/>"
    assert empty is None
    assert list(maps) == ["<OpenDRIVE/>", None]
    engine.dispose()


@pytest.mark.parametrize("first_branch", ["20261127_01", "20261220_01"])
def test_combined_migration_preserves_maps_from_either_stack(
    tmp_path, store, first_branch
):
    url = f"sqlite:///{(tmp_path / 'combined.db').as_posix()}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "20261107_01")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO scenarios (scenario_id, name_of_scenario, revision, file_)"
                " VALUES ('sc-1', 'S', 7, '<OpenDRIVE/>')"
            )
        )
    command.upgrade(config, first_branch)
    command.upgrade(config, "head")
    with engine.connect() as connection:
        version = connection.execute(
            text(
                "SELECT v.iid, v.map_key FROM scenario_versions v "
                "JOIN scenarios s ON s.default_version_id = v.id"
            )
        ).one()
    assert version.iid == 7
    assert MapFiles(store).read(version.map_key) == "<OpenDRIVE/>"
    engine.dispose()
