"""Attach persisted provenance to order reads without inventing legacy values."""

import sqlalchemy as sa

from alembic import op

revision = "d74e21a098b3"
down_revision = "c6d04a31e9b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("source_type", sa.String(32), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("dataset_release_id", sa.String(64), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("scenario_id", sa.String(64), nullable=True),
    )
    op.create_foreign_key(
        "fk_orders_dataset_release",
        "orders",
        "dataset_releases",
        ["dataset_release_id"],
        ["release_id"],
    )
    op.create_foreign_key(
        "fk_orders_scenario",
        "orders",
        "scenarios",
        ["scenario_id"],
        ["scenario_id"],
    )


def downgrade() -> None:
    op.drop_constraint("fk_orders_scenario", "orders", type_="foreignkey")
    op.drop_constraint("fk_orders_dataset_release", "orders", type_="foreignkey")
    op.drop_column("orders", "scenario_id")
    op.drop_column("orders", "dataset_release_id")
    op.drop_column("orders", "source_type")
