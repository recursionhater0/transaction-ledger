from collections.abc import AsyncIterable

from psycopg import Error as PsycopgError
from sqlalchemy.exc import DBAPIError
from stamina import Attempt
from stamina import retry_context


def is_serialization_conflict(error: Exception) -> bool:
    if not isinstance(error, DBAPIError) or not isinstance(error.orig, PsycopgError):
        return False
    # 40001 is serialization_failure, 40P01 is deadlock_detected
    return error.orig.sqlstate in {"40001", "40P01"}


def retry_on_conflict(max_retries: int) -> AsyncIterable[Attempt]:
    return retry_context(
        on=is_serialization_conflict,
        attempts=max_retries,
        # ten attempts wait about 0.5 s in total, the rest of the budget runs the transaction
        timeout=2,
        wait_initial=0.005,
        wait_max=0.08,
        wait_jitter=0.005,
    )
