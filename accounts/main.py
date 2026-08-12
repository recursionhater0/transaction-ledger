import uvicorn

from accounts.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "accounts.app:app",
        host=settings.host,
        port=settings.port,
        workers=settings.workers,
        log_level=settings.log_level,
    )


if __name__ == "__main__":
    main()
