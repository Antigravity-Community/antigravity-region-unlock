"""Rotating file logger for agu (~/.agu/agu.log)."""
from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler

_LOGGER: logging.Logger | None = None


def log_path() -> str:
    return os.path.join(os.path.expanduser("~"), ".agu", "agu.log")


def get_logger() -> logging.Logger:
    global _LOGGER
    if _LOGGER is not None:
        return _LOGGER
    logger = logging.getLogger("agu")
    logger.setLevel(logging.INFO)
    path = log_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        handler = RotatingFileHandler(path, maxBytes=512_000, backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(handler)
    except OSError:
        logger.addHandler(logging.NullHandler())
    _LOGGER = logger
    return logger


def tail(lines: int = 40) -> list[str]:
    path = log_path()
    if not os.path.isfile(path):
        return []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()[-lines:]
    except OSError:
        return []
