import logging
import os
from typing import Optional


def setup_logger(
    name: str,
    log_file: str,
    level: str = "INFO",
    log_format: Optional[str] = None,
    date_format: Optional[str] = None,
) -> logging.Logger:
    if log_format is None:
        log_format = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    if date_format is None:
        date_format = "%Y-%m-%d %H:%M:%S"

    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))

    if not logger.handlers:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(getattr(logging, level.upper()))

        formatter = logging.Formatter(log_format, datefmt=date_format)
        file_handler.setFormatter(formatter)

        logger.addHandler(file_handler)

        console_handler = logging.StreamHandler()
        console_handler.setLevel(getattr(logging, level.upper()))
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    return logger


def get_logger(name: str, config: dict) -> logging.Logger:
    log_config = config.get("logging", {})
    log_file = log_config.get("file", "otodom_scraper.log")
    level = log_config.get("level", "INFO")
    log_format = log_config.get("format")
    date_format = log_config.get("date_format")

    os.makedirs(
        os.path.dirname(log_file) if os.path.dirname(log_file) else ".", exist_ok=True
    )

    return setup_logger(name, log_file, level, log_format, date_format)
