"""Centralized logging utility for console and file execution logs."""

from datetime import datetime
import logging
from pathlib import Path

from config.config import Config

# One timestamped log file per test run so all pages and tests share a single timeline
_RUN_TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_FRAMEWORK_LOGGER_NAME = "salesforce_automation"


def _configure_framework_logger() -> logging.Logger:
    """Configure the parent framework logger once with file and console handlers."""
    framework_logger = logging.getLogger(_FRAMEWORK_LOGGER_NAME)
    if framework_logger.handlers:
        return framework_logger

    framework_logger.setLevel(logging.INFO)
    formatter = logging.Formatter(fmt=_LOG_FORMAT, datefmt=_DATE_FORMAT)

    # Ensure logs directory exists before opening FileHandler
    log_dir: Path = Config.LOGS_DIR
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file: Path = log_dir / f"execution_{_RUN_TIMESTAMP}.log"

    file_handler = logging.FileHandler(log_file, mode="a", encoding="utf-8")
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    framework_logger.addHandler(file_handler)
    framework_logger.addHandler(console_handler)

    return framework_logger


def get_logger(name: str) -> logging.Logger:
    """Return a child logger tied to the shared framework logging configuration."""
    _configure_framework_logger()
    clean_name = name.strip() or "default"
    return logging.getLogger(f"{_FRAMEWORK_LOGGER_NAME}.{clean_name}")
