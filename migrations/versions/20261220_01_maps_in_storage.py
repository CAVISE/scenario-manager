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
    sa.column("map_sha256", sa.String),
)


def upgrade() -> None:
    op.add_column("scenarios", sa.Column("map_sha256", sa.String(length=64)))
    op.add_column("simulation_runs", sa.Column("map_sha256", sa.String(length=64)))
    connection = op.get_bind()
    query = sa.select(scenarios.c.id).where(scenarios.c.file_.is_not(None))
    for scenario_id in connection.scalars(query).all():
        opendrive = connection.scalar(
            sa.select(scenarios.c.file_).where(scenarios.c.id == scenario_id)
        )
        connection.execute(
            scenarios.update()
            .where(scenarios.c.id == scenario_id)
            .values(map_sha256=MapFiles(get_store()).save(opendrive))
        )
    with op.batch_alter_table("scenarios") as batch:
        batch.drop_column("file_")


def downgrade() -> None:
    op.add_column("scenarios", sa.Column("file_", sa.Text()))
    connection = op.get_bind()
    query = sa.select(scenarios.c.id, scenarios.c.map_sha256).where(
        scenarios.c.map_sha256.is_not(None)
    )
    for row in connection.execute(query).all():
        connection.execute(
            scenarios.update()
            .where(scenarios.c.id == row.id)
            .values(file_=MapFiles(get_store()).read(row.map_sha256))
        )
    with op.batch_alter_table("scenarios") as batch:
        batch.drop_column("map_sha256")
    with op.batch_alter_table("simulation_runs") as batch:
        batch.drop_column("map_sha256")
