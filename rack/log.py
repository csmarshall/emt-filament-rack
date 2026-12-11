"""Shared logging setup: timestamped, level set by --log-level or LOG_LEVEL."""
import logging
import os

FORMAT = "%(asctime)s %(levelname)-5s %(name)s: %(message)s"


def setup(level: str | None = None) -> None:
    """Configure root logging."""
    logging.basicConfig(format=FORMAT, level=(level or os.environ.get("LOG_LEVEL", "INFO")).upper())
