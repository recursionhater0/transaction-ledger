from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import accounts
from app.api.routes import health
from app.api.routes import transfers
from app.core.config import Settings
from app.db.session import create_engine
from app.db.session import create_session_factory


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(settings)
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        app.state.settings = settings
        try:
            yield
        finally:
            await engine.dispose()

    app = FastAPI(
        title="Transaction Ledger API",
        version=settings.app_version,
        lifespan=lifespan,
    )
    app.include_router(health.router)
    app.include_router(accounts.router)
    app.include_router(transfers.router)
    return app
