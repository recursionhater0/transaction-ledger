from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine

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
