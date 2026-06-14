"""Logging configuration helpers."""

import logging


def get_logger(name: str) -> logging.Logger:
    """Return a configured logger by name."""
    return logging.getLogger(name)
