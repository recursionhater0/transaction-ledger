from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from psycopg import Error as PsycopgError
from sqlalchemy import MetaData
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.orm import DeclarativeBase

from src.config import Settings

NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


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
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_pool_max_overflow,
    )
    SessionLocal.configure(bind=engine)


async def dispose_engine() -> None:
    global engine
    if engine is not None:
        await engine.dispose()
        engine = None


def is_serialization_conflict(error: Exception) -> bool:
    if not isinstance(error, DBAPIError) or not isinstance(error.orig, PsycopgError):
        return False
    # 40001 is serialization_failure, 40P01 is deadlock_detected
    return error.orig.sqlstate in {"40001", "40P01"}


@asynccontextmanager
async def open_session(*, serializable: bool = False) -> AsyncIterator[AsyncSession]:
    if engine is None:
        raise RuntimeError("Engine is not set, call set_engine() first")
    async with SessionLocal() as session:
        if serializable:
            await session.connection(execution_options={"isolation_level": "SERIALIZABLE"})
        try:
            yield session
        except BaseException:
            await session.rollback()
            raise
