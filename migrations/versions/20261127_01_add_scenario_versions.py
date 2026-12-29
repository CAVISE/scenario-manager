"""add scenario versions

Revision ID: 20261127_01
Revises: 20261107_01
Create Date: 2026-11-27 17:03:11.664181
"""

import json
import logging
from functools import partial
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from app.config import get_settings
from app.repositories.development_user import ensure_development_user_id
from app.security import hash_password, normalize_login

revision: str = "20261127_01"
down_revision: Union[str, Sequence[str], None] = "20261107_01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None
log = logging.getLogger("alembic.runtime.migration")


def _get_bootstrap_admin_id(connection: sa.Connection) -> int | None:
    settings = get_settings()
    login = settings.auth_bootstrap_admin_login
    if login is None:
        return None

    login = normalize_login(login)
    users = sa.table(
        "users",
        sa.column("id", sa.Integer),
        sa.column("login", sa.String),
        sa.column("password_hash", sa.String),
        sa.column("role", sa.String),
        sa.column("is_active", sa.Boolean),
    )
    user = connection.execute(
        sa.select(users.c.id, users.c.role).where(users.c.login == login)
    ).one_or_none()
    if user is not None:
        if user.role != "admin":
            raise RuntimeError(
                "AUTH_BOOTSTRAP_ADMIN_LOGIN belongs to a non-admin user."
            )
        return user.id

    password = settings.auth_bootstrap_admin_password
    if password is None:
        return None
    return connection.execute(
        users.insert()
        .values(
            login=login,
            password_hash=hash_password(password.get_secret_value()),
            role="admin",
            is_active=True,
        )
        .returning(users.c.id)
    ).scalar_one()


def _assign_legacy_owners() -> None:
    connection = op.get_bind()
    scenarios = sa.table(
        "scenarios", sa.column("id", sa.Integer), sa.column("owner_id", sa.Integer)
    )
    if connection.scalar(sa.select(scenarios.c.id).limit(1)) is None:
        return

    owner_id = _get_bootstrap_admin_id(connection)
    if owner_id is None:
        if get_settings().app_environment != "development":
            raise RuntimeError(
                "A bootstrap administrator is required to migrate scenarios."
            )
        owner_id = ensure_development_user_id(connection)
    connection.execute(scenarios.update().values(owner_id=owner_id))


def _keep_last_json_keys(pairs: list[tuple], *, duplicate_keys: set[str]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            duplicate_keys.add(key)
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"Non-standard JSON value: {value}")


def _prepare_legacy_content(raw: str | None) -> tuple[str, str | None, list[str]]:
    if raw is None:
        return "null", None, []

    duplicate_keys: set[str] = set()
    try:
        parsed = json.loads(
            raw,
            object_pairs_hook=partial(
                _keep_last_json_keys, duplicate_keys=duplicate_keys
            ),
            parse_constant=_reject_json_constant,
            parse_int=str,
            parse_float=str,
        )
    except (ValueError, RecursionError) as exc:
        return json.dumps(raw, ensure_ascii=True), None, [str(exc)]

    issues = []
    if duplicate_keys:
        issues.append("Duplicate JSON keys in original text")

    groups = parsed.get("scenario_text") if isinstance(parsed, dict) else parsed
    if groups is not None and not isinstance(groups, list):
        issues.append("Scenario content must contain a list of groups")
    elif groups and any(not isinstance(group, dict) for group in groups):
        issues.append("Scenario groups must be JSON objects")

    return raw, raw if duplicate_keys else None, issues


def _insert_legacy_version(
    connection: sa.Connection, statement: sa.Insert, row: sa.RowMapping, map_column: str
) -> list[str]:
    content, legacy_text, issues = _prepare_legacy_content(row["scenario_text"])

    iid = row["revision"]
    if iid is None or iid < 1:
        issues.append(f"Invalid revision {iid!r}; saved as version 1")
        iid = 1

    values = {
        "scenario_id": row["id"],
        "iid": iid,
        "raw_content": content,
        "legacy_scenario_text": legacy_text,
        "saved_at": row["updated_at"] or row["created_at"],
        "map": row["map"],
        map_column: row[map_column],
        "preview": row["preview"],
    }

    try:
        with connection.begin_nested():
            connection.execute(statement, values)
    except sa.exc.DataError as exc:
        if connection.dialect.name != "postgresql":
            raise

        diagnostic = getattr(exc.orig, "diag", None)
        message = getattr(diagnostic, "message_primary", None)
        issues.append(f"JSONB rejected content: {message or 'invalid JSONB value'}")
        values["raw_content"] = json.dumps(
            row["scenario_text"],
            ensure_ascii=True,
        )
        values["legacy_scenario_text"] = None
        with connection.begin_nested():
            connection.execute(statement, values)

    return issues


def _copy_existing_scenarios(versions: sa.Table, map_column: str) -> None:
    connection = op.get_bind()
    raw_content = sa.bindparam("raw_content", type_=sa.Text())
    insert_version = versions.insert().values(
        content=(
            sa.cast(raw_content, postgresql.JSONB())
            if connection.dialect.name == "postgresql"
            else raw_content
        ),
        created_at=sa.func.coalesce(
            sa.bindparam("saved_at", type_=sa.DateTime(timezone=True)),
            sa.func.current_timestamp(),
        ),
    )

    statement = sa.text(
        f"""
        SELECT
            id, scenario_id, revision, scenario_text,
            created_at, updated_at, map, {map_column}, preview
        FROM scenarios
        ORDER BY id
        """
    ).columns(
        created_at=sa.DateTime(timezone=True),
        updated_at=sa.DateTime(timezone=True),
    )

    migrated = 0
    records_with_issues = 0

    with connection.execute(statement.execution_options(yield_per=10)) as result:
        for row in result.mappings():
            issues = _insert_legacy_version(connection, insert_version, row, map_column)
            migrated += 1

            if issues:
                records_with_issues += 1
                log.warning(
                    "Scenario migration issue: id=%s scenario_id=%r issues=%s",
                    row["id"],
                    row["scenario_id"],
                    json.dumps(issues, ensure_ascii=True),
                )

    log.info(
        "Scenario version migration report: migrated=%s, records_with_issues=%s",
        migrated,
        records_with_issues,
    )


def upgrade() -> None:
    columns = sa.inspect(op.get_bind()).get_columns("scenarios")
    map_column = "map_key" if any(c["name"] == "map_key" for c in columns) else "file_"
    map_type = sa.String(128) if map_column == "map_key" else sa.Text()
    versions = op.create_table(
        "scenario_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("scenario_id", sa.Integer(), nullable=False),
        sa.Column("iid", sa.Integer(), nullable=False),
        sa.Column(
            "content",
            sa.JSON().with_variant(
                postgresql.JSONB(astext_type=sa.Text()), "postgresql"
            ),
            nullable=False,
        ),
        sa.Column("legacy_scenario_text", sa.Text(), nullable=True),
        sa.Column("previous_version_id", sa.Integer(), nullable=True),
        sa.Column("author_id", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("map", sa.String(), nullable=True),
        sa.Column(map_column, map_type, nullable=True),
        sa.Column("preview", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.Uuid(), nullable=True),
        sa.Column("request_hash", sa.String(64), nullable=True),
        sa.CheckConstraint("iid > 0", name="ck_scenario_versions_iid_positive"),
        sa.CheckConstraint(
            "previous_version_id IS NULL OR previous_version_id <> id",
            name="ck_scenario_versions_previous_not_self",
        ),
        sa.CheckConstraint(
            "(idempotency_key IS NULL) = (request_hash IS NULL)",
            name="ck_scenario_versions_idempotency_pair",
        ),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["scenario_id", "previous_version_id"],
            ["scenario_versions.scenario_id", "scenario_versions.id"],
            name="fk_scenario_versions_previous",
        ),
        sa.ForeignKeyConstraint(
            ["scenario_id"],
            ["scenarios.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "scenario_id", "id", name="uq_scenario_versions_scenario_id"
        ),
        sa.UniqueConstraint(
            "scenario_id", "iid", name="uq_scenario_versions_scenario_iid"
        ),
        sa.UniqueConstraint(
            "scenario_id",
            "idempotency_key",
            name="uq_scenario_versions_idempotency_key",
        ),
    )
    with op.batch_alter_table("scenarios") as batch_op:
        batch_op.add_column(sa.Column("owner_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column("default_version_id", sa.Integer(), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "is_archived",
                sa.Boolean(),
                server_default=sa.false(),
                nullable=False,
            )
        )
        batch_op.create_foreign_key(
            "fk_scenarios_owner",
            "users",
            ["owner_id"],
            ["id"],
        )
    _assign_legacy_owners()
    _copy_existing_scenarios(versions, map_column)

    scenarios = sa.table(
        "scenarios",
        sa.column("id", sa.Integer),
        sa.column("default_version_id", sa.Integer),
    )
    default_version = (
        sa.select(versions.c.id)
        .where(versions.c.scenario_id == scenarios.c.id)
        .order_by(versions.c.iid.desc())
        .limit(1)
        .scalar_subquery()
    )
    op.get_bind().execute(scenarios.update().values(default_version_id=default_version))

    with op.batch_alter_table("scenarios") as batch_op:
        batch_op.create_foreign_key(
            "fk_scenarios_default_version",
            "scenario_versions",
            ["id", "default_version_id"],
            ["scenario_id", "id"],
            use_alter=True,
        )
        batch_op.alter_column("owner_id", existing_type=sa.Integer(), nullable=False)
        batch_op.drop_column("revision")
        batch_op.drop_column("scenario_text")
        batch_op.drop_column("map")
        batch_op.drop_column(map_column)
        batch_op.drop_column("preview")


def downgrade() -> None:
    raise RuntimeError("Downgrade would discard scenario version history.")
