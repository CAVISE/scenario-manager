from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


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
        "file_",
        "created_at",
        "updated_at",
    }
    assert "users" in inspector.get_table_names()
    assert {column["name"] for column in inspector.get_columns("sumo_networks")} == {
        "sha256",
        "content",
        "created_at",
    }
    engine.dispose()


def test_migrations_have_a_single_head():
    from alembic.script import ScriptDirectory

    heads = ScriptDirectory.from_config(Config("alembic.ini")).get_heads()

    assert len(heads) == 1
