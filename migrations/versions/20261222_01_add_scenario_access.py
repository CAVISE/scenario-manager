"""Add per-user scenario access.

Revision ID: 20261222_01
Revises: 20261127_01
"""

from alembic import op
import sqlalchemy as sa

revision = "20261222_01"
down_revision = "20261127_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scenario_access",
        sa.Column(
            "scenario_id", sa.Integer(), sa.ForeignKey("scenarios.id"), primary_key=True
        ),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("role", sa.String(16), nullable=False),
        sa.CheckConstraint(
            "role IN ('reader', 'editor')", name="ck_scenario_access_role"
        ),
    )
    op.create_index("ix_scenario_access_user_id", "scenario_access", ["user_id"])


def downgrade() -> None:
    op.drop_table("scenario_access")
