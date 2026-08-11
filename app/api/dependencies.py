from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncEngine

from app.services.accounts import AccountService


def get_engine(request: Request) -> AsyncEngine:
    engine: AsyncEngine = request.app.state.engine
    return engine


def get_account_service(request: Request) -> AccountService:
    return AccountService(request.app.state.session_factory)
