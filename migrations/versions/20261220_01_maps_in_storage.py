from alembic import op
import sqlalchemy as sa

from app.maps.files import MapFiles
from app.storage import get_store

revision = "20261220_01"
down_revision = "20261219_01"
branch_labels = None
depends_on = None

scenarios = sa.table(
    "scenarios",
    sa.column("id", sa.Integer),
    sa.column("file_", sa.Text),
    sa.column("map_key", sa.String),
)


def upgrade() -> None:
    op.add_column("simulation_runs", sa.Column("map_key", sa.String(length=128)))
    connection = op.get_bind()
    if sa.inspect(connection).has_table("scenario_versions"):
        return
    op.add_column("scenarios", sa.Column("map_key", sa.String(length=128)))
    maps = MapFiles(get_store())
    query = sa.select(scenarios.c.id).where(scenarios.c.file_.is_not(None))
    for scenario_id in connection.scalars(query).all():
        opendrive = connection.scalar(
            sa.select(scenarios.c.file_).where(scenarios.c.id == scenario_id)
        )
        connection.execute(
            scenarios.update()
            .where(scenarios.c.id == scenario_id)
            .values(map_key=maps.save(opendrive))
        )
    op.drop_column("scenarios", "file_")


def downgrade() -> None:
    connection = op.get_bind()
    op.drop_column("simulation_runs", "map_key")
    if sa.inspect(connection).has_table("scenario_versions"):
        return
    op.add_column("scenarios", sa.Column("file_", sa.Text()))
    maps = MapFiles(get_store())
    query = sa.select(scenarios.c.id, scenarios.c.map_key).where(
        scenarios.c.map_key.is_not(None)
    )
    for row in connection.execute(query).all():
        connection.execute(
            scenarios.update()
            .where(scenarios.c.id == row.id)
            .values(file_=maps.read(row.map_key))
        )
    op.drop_column("scenarios", "map_key")
