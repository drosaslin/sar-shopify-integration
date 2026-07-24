"""Logger configuration using loguru."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass

from dotenv import load_dotenv
from loguru import logger


@dataclass(frozen=True)
class LoggerSettings:
    level: str = "INFO"
    log_file: str | None = None
    rotation: str = "10 MB"
    retention: str = "7 days"
    serialize: bool = False


def load_logger_settings() -> LoggerSettings:
    """Build logger settings from environment variables."""
    load_dotenv()
    log_file = os.environ.get("LOG_FILE") or None
    return LoggerSettings(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        log_file=log_file,
        rotation=os.environ.get("LOG_ROTATION", "10 MB"),
        retention=os.environ.get("LOG_RETENTION", "7 days"),
        serialize=os.environ.get("LOG_SERIALIZE", "false").lower() == "true",
    )


def setup_logger(settings: LoggerSettings | None = None):
    """Configure loguru and return the shared logger instance."""
    settings = settings or load_logger_settings()

    logger.remove()
    logger.add(
        sys.stderr,
        level=settings.level,
        backtrace=True,
        diagnose=True,
    )

    if settings.log_file:
        log_dir = os.path.dirname(settings.log_file)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)

        logger.add(
            settings.log_file,
            level=settings.level,
            rotation=settings.rotation,
            retention=settings.retention,
            serialize=settings.serialize,
            backtrace=True,
            diagnose=True,
        )

    return logger
