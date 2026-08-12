from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from accounts.database import Engine


class HealthService:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    async def is_database_reachable(self) -> bool:
        try:
            async with self._engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return False
        return True
