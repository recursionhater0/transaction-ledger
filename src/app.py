from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from src.api import accounts
from src.api import health
from src.api import transfers
from src.config import Settings
from src.config import get_settings
from src.database import dispose_engine
from src.database import is_serialization_conflict
from src.database import set_engine
from src.logging import configure_logging
from src.services.errors import BaseError
from src.services.errors import DatabaseUnavailableError
from src.services.errors import ErrorInfo
from src.services.errors import ErrorResponse
from src.services.errors import TooManyRetriesError
from src.services.errors import ValidationError


def _error_response(error: type[BaseError], headers: dict[str, str] | None = None) -> JSONResponse:
    content = ErrorResponse(error=ErrorInfo(code=error.code, message=error.message))
    return JSONResponse(status_code=error.status, content=content.model_dump(), headers=headers)


def create_app(settings: Settings) -> FastAPI:
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        set_engine(settings)
        try:
            yield
        finally:
            await dispose_engine()

    application = FastAPI(
        title="Transaction Ledger API",
        version=settings.app_version,
        lifespan=lifespan,
    )

    # noinspection PyUnusedLocal
    @application.exception_handler(BaseError)
    async def report_domain_error(request: Request, error: BaseError) -> JSONResponse:
        return _error_response(type(error))

    # noinspection PyUnusedLocal
    @application.exception_handler(OperationalError)
    async def report_database_error(request: Request, error: OperationalError) -> JSONResponse:
        if is_serialization_conflict(error):
            return _error_response(TooManyRetriesError, {"Retry-After": "1"})
        return _error_response(DatabaseUnavailableError, {"Retry-After": "5"})

    # noinspection PyUnusedLocal
    @application.exception_handler(RequestValidationError)
    async def report_validation_error(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        return _error_response(ValidationError)

    application.include_router(health.router)
    application.include_router(accounts.router)
    application.include_router(transfers.router)
    return application


app = create_app(get_settings())
