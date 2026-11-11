"""PostgreSQL fixtures use migrated, temporary schemas in the test database."""

import hashlib
import uuid
from argparse import Namespace
from contextlib import asynccontextmanager
from pathlib import Path

import pytest

try:
    from alembic.config import Config
    from sqlalchemy import make_url, text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool

    from alembic import command
    from order_care.db.config import db_settings
    from order_care.db.models import DatasetRelease

    HAS_DB_FIXTURES = True
except ImportError:
    HAS_DB_FIXTURES = False
    Config = None
    command = None

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def reset_rate_limit_store():
    """Xóa bộ đệm tần suất yêu cầu trước mỗi ca kiểm thử để tránh 429 do dồn tích."""
    try:
        from order_care.app import _rate_limit_store

        _rate_limit_store.clear()
    except (ImportError, AttributeError):
        pass


@pytest.fixture(autouse=True)
def reset_vector_cache():
    """Xóa bộ đệm LRU vector nhúng trước mỗi ca kiểm thử."""
    try:
        from order_care.policies.embeddings import _global_vector_cache

        _global_vector_cache.clear()
    except (ImportError, AttributeError):
        pass


@asynccontextmanager
async def _postgres_schema():
    if not HAS_DB_FIXTURES:
        raise RuntimeError(
            "Database dependencies (alembic, sqlalchemy) are not installed."
        )
    test_url = make_url(db_settings.test_database_url)
    app_url = make_url(db_settings.database_url)
    if (test_url.host, test_url.port, test_url.database) == (
        app_url.host,
        app_url.port,
        app_url.database,
    ):
        raise RuntimeError("TEST_DATABASE_URL must use a separate database.")

    schema = f"m1_test_{uuid.uuid4().hex}"
    admin = create_async_engine(test_url, poolclass=NullPool)
    engine = create_async_engine(
        test_url,
        connect_args={"options": f"-csearch_path={schema},public"},
        poolclass=NullPool,
    )
    created = False
    try:
        async with admin.begin() as connection:
            vector_exists = await connection.scalar(
                text(
                    "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')"
                )
            )
            if not vector_exists:
                raise RuntimeError("Install the vector extension in the test database.")
            await connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
            created = True
        yield engine
    finally:
        await engine.dispose()
        try:
            if created:
                async with admin.begin() as connection:
                    await connection.exec_driver_sql(f'DROP SCHEMA "{schema}" CASCADE')
        finally:
            await admin.dispose()


@pytest.fixture
def postgres_schema():
    return _postgres_schema


@pytest.fixture(scope="session")
def migrate_schema():
    if not HAS_DB_FIXTURES:

        def noop_migrate(*args, **kwargs):
            raise RuntimeError("Database dependencies are not installed.")

        return noop_migrate

    def migrate(connection, revision="head", dataset_release_map=None):
        config = Config(str(ROOT / "alembic.ini"))
        config.set_main_option("script_location", str(ROOT / "alembic"))
        config.attributes["connection"] = connection
        config.attributes["version_table_schema"] = connection.scalar(
            text("SELECT current_schema()")
        )
        config.cmd_opts = Namespace(
            x=[f"dataset_release_map={dataset_release_map}"]
            if dataset_release_map
            else []
        )
        command.upgrade(config, revision)
        if revision == "head":
            # Autogenerate represents the connection's default schema as None.
            config.attributes["version_table_schema"] = None
            command.check(config)

    return migrate


@pytest.fixture(scope="session")
async def test_engine(migrate_schema):
    async with _postgres_schema() as engine:
        async with engine.begin() as connection:
            await connection.run_sync(migrate_schema)
        manifest = b'{"source_type":"synthetic","generator_version":"m1-tests-v1"}'
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session, session.begin():
            session.add(
                DatasetRelease(
                    release_id="m1-tests-v1",
                    dataset_name="m1-test-fixtures",
                    version="m1-tests-v1",
                    license="synthetic",
                    manifest_sha256=hashlib.sha256(manifest).hexdigest(),
                    report_json=manifest.decode("utf-8"),
                )
            )
        yield engine


@pytest.fixture
async def db_session(test_engine):
    factory = async_sessionmaker(test_engine, expire_on_commit=False, autoflush=False)
    async with factory() as session:
        yield session
        await session.rollback()
