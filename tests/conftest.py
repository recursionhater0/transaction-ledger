from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from src.app import create_app
from src.config import Settings
from src.database import dispose_engine
from src.database import set_engine
from src.database import transaction
from src.models import Base


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings(postgres_db="ledger_test")


@pytest.fixture(scope="session")
async def database(settings: Settings) -> AsyncIterator[None]:
    admin_engine = create_async_engine(Settings().database_url, isolation_level="AUTOCOMMIT")
    async with admin_engine.connect() as connection:
        exists = await connection.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": settings.postgres_db},
        )
        if not exists:
            await connection.execute(text(f'CREATE DATABASE "{settings.postgres_db}"'))
    await admin_engine.dispose()
    schema_engine = create_async_engine(settings.database_url)
    async with schema_engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    await schema_engine.dispose()
    set_engine(settings)
    yield
    await dispose_engine()


@pytest.fixture(scope="session")
async def client(settings: Settings, database: None) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=create_app(settings))
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client


@pytest.fixture(autouse=True)
async def clean_tables(database: None) -> None:
    async with transaction() as session:
        await session.execute(text("TRUNCATE TABLE events, transfers, accounts CASCADE"))
        await session.commit()
