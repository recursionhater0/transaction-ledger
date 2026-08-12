from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi import Request
from fastapi.responses import JSONResponse

from app.api import accounts
from app.api import health
from app.api import transfers
from app.config import Settings
from app.config import get_settings
from app.database import dispose_engine
from app.database import set_engine
from app.services.errors import BaseError


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        set_engine(settings)
        try:
            yield
        finally:
            await dispose_engine()

    app = FastAPI(
        title="Transaction Ledger API",
        version=settings.app_version,
        lifespan=lifespan,
    )

    @app.exception_handler(BaseError)
    async def report_domain_error(request: Request, error: BaseError) -> JSONResponse:
        return JSONResponse(
            status_code=error.status,
            content={"error": {"code": error.code, "message": error.message}},
        )

    app.include_router(health.router)
    app.include_router(accounts.router)
    app.include_router(transfers.router)
    return app


app = create_app(get_settings())
