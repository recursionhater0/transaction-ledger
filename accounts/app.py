from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from accounts.api import accounts
from accounts.api import health
from accounts.api import transfers
from accounts.config import Settings
from accounts.config import get_settings
from accounts.database import create_engine
from accounts.database import create_session_factory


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


app = create_app(get_settings())
