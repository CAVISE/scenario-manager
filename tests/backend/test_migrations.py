from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.maps.files import MapFiles


def test_alembic_upgrade_creates_scenarios_table(tmp_path):
    database_path = tmp_path / "migration.db"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path.as_posix()}")

    command.upgrade(config, "head")

    engine = create_engine(f"sqlite:///{database_path.as_posix()}")
    inspector = inspect(engine)
    assert "scenarios" in inspector.get_table_names()
    assert "alembic_version" in inspector.get_table_names()
    assert {column["name"] for column in inspector.get_columns("scenarios")} == {
        "id",
        "revision",
        "scenario_id",
        "name_of_scenario",
        "map",
        "scenario_text",
        "preview",
        "annotation",
        "map_sha256",
        "created_at",
        "updated_at",
    }
    assert "users" in inspector.get_table_names()
    assert "run_files" in inspector.get_table_names()
    engine.dispose()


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

    command.upgrade(config, "head")
    with engine.connect() as connection:
        hashes = connection.execute(
            text("SELECT map_sha256 FROM scenarios ORDER BY scenario_id")
        ).scalars()
        sha256, empty = hashes
    command.downgrade(config, "20261219_01")
    with engine.connect() as connection:
        maps = connection.execute(
            text("SELECT file_ FROM scenarios ORDER BY scenario_id")
        ).scalars()

    assert MapFiles(store).read(sha256) == "<OpenDRIVE/>"
    assert empty is None
    assert list(maps) == ["<OpenDRIVE/>", None]
    engine.dispose()
