"""Migrations must preserve legacy rows or roll back without data loss."""

import json

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

BASE_REVISION = "b5923f24e80e"


async def seed_legacy(connection):
    await connection.execute(
        text("""
        INSERT INTO dataset_releases VALUES (
            'legacy-release', 'synthetic-migration-fixture', '1', 'synthetic',
            now(), repeat('a', 64), '{}'
        )
    """)
    )
    await connection.execute(
        text("""
        INSERT INTO scenarios VALUES (
            'legacy-scenario', 'Legacy scenario', 'Synthetic migration fixture',
            'synthetic', '1', 1, NULL, '2018-05-01T00:00:00-03:00', '{}', 'lookup', now()
        )
    """)
    )
    await connection.execute(
        text("""
        INSERT INTO principals VALUES (
            'legacy-principal', 'legacy-user', 'unused', 'customer',
            'Synthetic user', 'legacy-customer', now()
        )
    """)
    )
    await connection.execute(
        text("""
        INSERT INTO orders VALUES (
            'legacy-order', 'legacy-customer', 'processing', '2018-05-01',
            NULL, NULL, NULL, '2018-05-15', false
        )
    """)
    )
    await connection.execute(
        text("""
        INSERT INTO action_quotes VALUES (
            'legacy-quote', 'legacy-order', 'legacy-principal', 'cancel', 100,
            'Synthetic reason', 'POL-05', 'DEMO-1', 'hash', 'token',
            now() + interval '15 minutes', 'issued', now()
        )
    """)
    )
    await connection.execute(
        text("""
        INSERT INTO action_requests VALUES (
            'legacy-request', 'legacy-order', 'legacy-principal', 'legacy-scenario',
            'cancel', 100, 'Synthetic reason', 'POL-05', 'DEMO-1', 'legacy-quote',
            'pending_approval', 1, true, now() + interval '24 hours', now(), now()
        )
    """)
    )


def release_map(tmp_path):
    path = tmp_path / "release-map.json"
    path.write_text(
        json.dumps(
            {
                "scenarios": {"legacy-scenario": "legacy-release"},
                "action_requests": {"legacy-request": "legacy-release"},
            }
        ),
        encoding="utf-8",
    )
    return path


@pytest.mark.anyio
async def test_legacy_backfill_preserves_rows(
    postgres_schema, migrate_schema, tmp_path
):
    async with postgres_schema() as engine:
        async with engine.begin() as connection:
            await connection.run_sync(migrate_schema, BASE_REVISION)
            await seed_legacy(connection)
        async with engine.begin() as connection:
            await connection.run_sync(
                migrate_schema, dataset_release_map=release_map(tmp_path)
            )
        async with engine.connect() as connection:
            scenario = (
                await connection.execute(
                    text("SELECT scenario_name, dataset_release_id FROM scenarios")
                )
            ).one()
            request = (
                await connection.execute(
                    text(
                        "SELECT amount_centavos, dataset_release_id FROM action_requests"
                    )
                )
            ).one()
            assert scenario == ("Legacy scenario", "legacy-release")
            assert request == (100, "legacy-release")


@pytest.mark.anyio
@pytest.mark.parametrize(
    "mapping_kind", ["missing", "partial", "unknown_release", "invalid"]
)
async def test_bad_backfill_rolls_back(
    postgres_schema, migrate_schema, tmp_path, mapping_kind
):
    async with postgres_schema() as engine:
        async with engine.begin() as connection:
            await connection.run_sync(migrate_schema, BASE_REVISION)
            await seed_legacy(connection)
        mapping_path = None
        if mapping_kind != "missing":
            mapping_path = release_map(tmp_path)
            mappings = json.loads(mapping_path.read_text(encoding="utf-8"))
            if mapping_kind == "partial":
                mappings["action_requests"] = {}
            elif mapping_kind == "unknown_release":
                mappings["action_requests"]["legacy-request"] = "missing"
            else:
                mappings["scenarios"] = []
            mapping_path.write_text(json.dumps(mappings), encoding="utf-8")
        with pytest.raises((IntegrityError, ValueError)):
            async with engine.begin() as connection:
                await connection.run_sync(
                    migrate_schema, dataset_release_map=mapping_path
                )
        async with engine.connect() as connection:
            assert (
                await connection.scalar(text("SELECT version_num FROM alembic_version"))
                == BASE_REVISION
            )
            assert (
                await connection.scalar(
                    text("SELECT amount_centavos FROM action_requests")
                )
                == 100
            )
            columns = await connection.run_sync(
                lambda c: {
                    column["name"] for column in inspect(c).get_columns("scenarios")
                }
            )
            assert "dataset_release_id" not in columns


@pytest.mark.anyio
@pytest.mark.parametrize("bad_data", ["orphan_scenario", "duplicate_order"])
async def test_invalid_legacy_history_blocks_upgrade(
    postgres_schema, migrate_schema, tmp_path, bad_data
):
    async with postgres_schema() as engine:
        async with engine.begin() as connection:
            await connection.run_sync(migrate_schema, BASE_REVISION)
            await seed_legacy(connection)
            scenario_id = (
                "missing" if bad_data == "orphan_scenario" else "legacy-scenario"
            )
            await connection.execute(
                text("""
                INSERT INTO conversations VALUES (
                    'legacy-conversation', 'legacy-principal', NULL, :scenario, now(), now()
                )
            """),
                {"scenario": scenario_id},
            )
            if bad_data == "duplicate_order":
                await connection.execute(
                    text("""
                    INSERT INTO messages VALUES
                        ('m1', 'legacy-conversation', 'customer', 'legacy-principal', 'One', 1, now()),
                        ('m2', 'legacy-conversation', 'customer', 'legacy-principal', 'Two', 1, now())
                """)
                )
        with pytest.raises(IntegrityError):
            async with engine.begin() as connection:
                await connection.run_sync(
                    migrate_schema, dataset_release_map=release_map(tmp_path)
                )
        async with engine.connect() as connection:
            assert (
                await connection.scalar(text("SELECT version_num FROM alembic_version"))
                == BASE_REVISION
            )
            assert (
                await connection.scalar(text("SELECT count(*) FROM conversations")) == 1
            )
