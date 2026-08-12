from collections.abc import AsyncIterable
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends
from fastapi import Request
from psycopg import Error as PsycopgError
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine
from stamina import Attempt
from stamina import retry_context

from accounts.config import Settings


def create_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(settings.database_url, pool_pre_ping=True)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


def _engine(request: Request) -> AsyncEngine:
    engine: AsyncEngine = request.app.state.engine
    return engine


Engine = Annotated[AsyncEngine, Depends(_engine)]


def _session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    return session_factory


SessionFactory = Annotated[async_sessionmaker[AsyncSession], Depends(_session_factory)]


@asynccontextmanager
async def transaction(
    session_factory: async_sessionmaker[AsyncSession], *, serializable: bool = False
) -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        if serializable:
            await session.connection(execution_options={"isolation_level": "SERIALIZABLE"})
        try:
            yield session
        except BaseException:
            await session.rollback()
            raise


def is_serialization_conflict(error: Exception) -> bool:
    if not isinstance(error, DBAPIError) or not isinstance(error.orig, PsycopgError):
        return False
    # 40001 is serialization_failure, 40P01 is deadlock_detected
    return error.orig.sqlstate in {"40001", "40P01"}


def retry_on_conflict(max_retries: int) -> AsyncIterable[Attempt]:
    return retry_context(
        on=is_serialization_conflict,
        attempts=max_retries,
        # ten attempts wait about 0.5 s in total, the rest of the budget runs the transaction
        timeout=2,
        wait_initial=0.005,
        wait_max=0.08,
        wait_jitter=0.005,
    )
