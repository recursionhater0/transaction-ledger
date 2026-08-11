from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings
from pydantic_settings import SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_version: str = "0.0.0-dev"

    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1

    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str
    postgres_port: int = 5432

    log_level: Literal["critical", "error", "warning", "info", "debug"] = "info"
    # applications using this level must be prepared to retry transactions
    # due to serialization failures
    # https://www.postgresql.org/docs/current/transaction-iso.html#XACT-SERIALIZABLE
    transfer_max_retries: int = 10

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


@lru_cache
def get_settings() -> Settings:
    # noinspection PyArgumentList
    return Settings()
