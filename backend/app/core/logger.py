import sys

from loguru import logger

from app.config.path_conf import LOG_DIR
from app.config.setting import settings


LOG_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
    "<level>{message}</level>"
)


def setup_logger() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    logger.remove()

    logger.add(
        sys.stdout,
        level=settings.LOGGER_LEVEL,
        format=LOG_FORMAT,
    )

    logger.add(
        str(LOG_DIR / "app.log"),
        level=settings.LOGGER_LEVEL,
        format=LOG_FORMAT,
        rotation="10 MB",
        retention="7 days",
        encoding="utf-8",
    )


setup_logger()