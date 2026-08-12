from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncEngine

from accounts.services.accounts import AccountService
from accounts.services.transfers import TransferService


def get_engine(request: Request) -> AsyncEngine:
    engine: AsyncEngine = request.app.state.engine
    return engine


def get_account_service(request: Request) -> AccountService:
    return AccountService(request.app.state.session_factory)


def get_transfer_service(request: Request) -> TransferService:
    return TransferService(
        request.app.state.session_factory,
        request.app.state.settings.transfer_max_retries,
    )
