from collections.abc import AsyncIterable
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from psycopg import Error as PsycopgError
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine
from stamina import Attempt
from stamina import retry_context

from app.config import Settings

engine: AsyncEngine | None = None
SessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    autoflush=False, expire_on_commit=False
)


def set_engine(settings: Settings) -> None:
    global engine
    engine = create_async_engine(
        settings.database_url,
        echo=settings.log_level == "debug",
        pool_pre_ping=True,
    )
    SessionLocal.configure(bind=engine)


async def dispose_engine() -> None:
    global engine
    if engine is not None:
        await engine.dispose()
        engine = None


@asynccontextmanager
async def transaction(*, serializable: bool = False) -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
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
