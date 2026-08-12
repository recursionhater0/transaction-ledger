from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.database import transaction


class HealthService:
    async def is_database_reachable(self) -> bool:
        try:
            async with transaction() as session:
                await session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return False
        return True
