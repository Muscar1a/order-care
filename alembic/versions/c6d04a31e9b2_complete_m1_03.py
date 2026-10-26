"""Link dataset releases and scenarios; constrain message order."""

import json
from pathlib import Path

import sqlalchemy as sa

from alembic import context, op

revision = "c6d04a31e9b2"
down_revision = "b5923f24e80e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    mapping_path = context.get_x_argument(as_dictionary=True).get("dataset_release_map")
    mappings = (
        json.loads(Path(mapping_path).read_text(encoding="utf-8"))
        if mapping_path
        else {}
    )
    if not isinstance(mappings, dict) or set(mappings) - {
        "scenarios",
        "action_requests",
    }:
        raise ValueError(
            "Dataset release map must contain scenarios and action_requests only."
        )

    for table_name, primary_key in (
        ("scenarios", "scenario_id"),
        ("action_requests", "request_id"),
    ):
        table_mappings = mappings.get(table_name, {})
        if not isinstance(table_mappings, dict) or any(
            not isinstance(key, str) or not isinstance(value, str)
            for key, value in table_mappings.items()
        ):
            raise ValueError(f"Invalid dataset release map for {table_name}.")

        op.add_column(
            table_name,
            sa.Column("dataset_release_id", sa.String(64), nullable=True),
        )
        table = sa.table(
            table_name,
            sa.column(primary_key, sa.String(64)),
            sa.column("dataset_release_id", sa.String(64)),
        )
        for record_id, release_id in table_mappings.items():
            op.execute(
                table.update()
                .where(table.c[primary_key] == op.inline_literal(record_id))
                .values(dataset_release_id=op.inline_literal(release_id))
            )

        op.create_foreign_key(
            f"fk_{table_name}_dataset_release",
            table_name,
            "dataset_releases",
            ["dataset_release_id"],
            ["release_id"],
        )
        # NOT NULL rejects an incomplete backfill instead of inventing provenance.
        op.alter_column(
            table_name,
            "dataset_release_id",
            existing_type=sa.String(64),
            nullable=False,
        )

    for table_name in ("conversations", "support_cases", "action_requests"):
        op.create_foreign_key(
            f"fk_{table_name}_scenario",
            table_name,
            "scenarios",
            ["scenario_id"],
            ["scenario_id"],
        )
    op.create_unique_constraint(
        "uq_message_order_per_conversation",
        "messages",
        ["conversation_id", "message_order"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_message_order_per_conversation", "messages", type_="unique")
    for table_name in ("conversations", "support_cases", "action_requests"):
        op.drop_constraint(f"fk_{table_name}_scenario", table_name, type_="foreignkey")
    for table_name in ("action_requests", "scenarios"):
        op.drop_constraint(
            f"fk_{table_name}_dataset_release", table_name, type_="foreignkey"
        )
        op.drop_column(table_name, "dataset_release_id")
