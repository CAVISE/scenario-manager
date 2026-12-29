"""Combine scenario history with S3 map storage."""

import sqlalchemy as sa
from alembic import op

from app.maps.files import MapFiles
from app.storage import get_store

revision = "20261225_01"
down_revision = ("20261127_01", "20261220_01")
branch_labels = None
depends_on = None

versions = sa.table(
    "scenario_versions",
    sa.column("id", sa.Integer),
    sa.column("file_", sa.Text),
    sa.column("map_key", sa.String),
)


def upgrade() -> None:
    connection = op.get_bind()
    columns = sa.inspect(connection).get_columns("scenario_versions")
    if any(column["name"] == "map_key" for column in columns):
        return
    op.add_column("scenario_versions", sa.Column("map_key", sa.String(128)))
    maps = MapFiles(get_store())
    ids = sa.select(versions.c.id).where(versions.c.file_.is_not(None))
    for version_id in connection.scalars(ids).all():
        opendrive = connection.scalar(
            sa.select(versions.c.file_).where(versions.c.id == version_id)
        )
        connection.execute(
            versions.update()
            .where(versions.c.id == version_id)
            .values(map_key=maps.save(opendrive))
        )
    op.drop_column("scenario_versions", "file_")


def downgrade() -> None:
    op.add_column("scenario_versions", sa.Column("file_", sa.Text()))
    connection = op.get_bind()
    maps = MapFiles(get_store())
    query = sa.select(versions.c.id, versions.c.map_key).where(
        versions.c.map_key.is_not(None)
    )
    for row in connection.execute(query).all():
        connection.execute(
            versions.update()
            .where(versions.c.id == row.id)
            .values(file_=maps.read(row.map_key))
        )
    op.drop_column("scenario_versions", "map_key")
