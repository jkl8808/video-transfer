from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from .config import APP_DIR

LOG_PATH = APP_DIR / "video-transfer.log"


def get_logger() -> logging.Logger:
    logger = logging.getLogger("video-transfer")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        try:
            handler = RotatingFileHandler(
                LOG_PATH, maxBytes=2 * 1024 * 1024, backupCount=2, encoding="utf-8"
            )
            handler.setFormatter(logging.Formatter("[%(asctime)s] %(message)s", "%Y-%m-%d %H:%M:%S"))
            logger.addHandler(handler)
        except OSError:
            logger.addHandler(logging.NullHandler())
    return logger


def log(message: str) -> None:
    get_logger().info(message)
