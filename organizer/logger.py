"""Centralised logging setup for the Smart File Organizer.

Every run produces a timestamped log file under the ``logs/`` directory while
also streaming a friendlier, level-appropriate view to the console. Configuring
logging in one place keeps formatting consistent across all modules.
"""

from __future__ import annotations

import logging
from pathlib import Path

from organizer.utils import ensure_directory, timestamp

LOGGER_NAME = "smart_file_organizer"

_FILE_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_CONSOLE_FORMAT = "%(levelname)-8s | %(message)s"


def configure_logging(log_dir: Path, verbose: bool = False) -> logging.Logger:
    """Configure and return the application logger.

    A file handler always records everything at ``DEBUG`` level for a complete
    audit trail. The console handler shows ``DEBUG`` when ``verbose`` is set and
    ``INFO`` otherwise, so normal runs stay readable.

    Args:
        log_dir: Directory in which to create the log file.
        verbose: When ``True``, the console shows debug-level detail.

    Returns:
        A configured :class:`logging.Logger` instance.
    """
    ensure_directory(log_dir)
    log_file = log_dir / f"organizer_{timestamp()}.log"

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.DEBUG)

    # Remove any handlers left over from a previous configuration so that
    # calling this function twice (e.g. in tests) does not duplicate output.
    logger.handlers.clear()
    logger.propagate = False

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(_FILE_FORMAT))
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG if verbose else logging.INFO)
    console_handler.setFormatter(logging.Formatter(_CONSOLE_FORMAT))
    logger.addHandler(console_handler)

    logger.debug("Logging initialised. Writing detailed log to %s", log_file)
    return logger


def get_logger() -> logging.Logger:
    """Return the shared application logger.

    Modules call this instead of :func:`logging.getLogger` directly so they all
    share the single, consistently-configured logger instance.
    """
    return logging.getLogger(LOGGER_NAME)
