"""Diagnostic logging setup with credential redaction."""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

from config.constants import get_runtime_data_dir

_SECRET_PATTERNS = [
    re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9\-._~+/]+=*"),
    re.compile(r"(?i)(password|passwd|pwd|secret|token|api_key|apikey|authorization)\s*[:=]\s*['\"]?([^\s,'\";]+)"),
]


class SecretRedactingFilter(logging.Filter):
    """Sanitize potential credentials or auth headers before writing logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        sanitized = redact_secrets(msg)
        if sanitized != msg:
            record.msg = sanitized
            record.args = ()
        return True


def redact_secrets(text: str) -> str:
    """Replace sensitive credential values in text with [REDACTED]."""
    result = text
    result = _SECRET_PATTERNS[0].sub(r"\1[REDACTED]", result)
    result = _SECRET_PATTERNS[1].sub(r"\1=[REDACTED]", result)
    return result


def setup_logging(log_dir: Path | None = None, level: int = logging.INFO) -> Path:
    """Configure root logger with rotating file handler and console handler."""
    target_dir = log_dir or (get_runtime_data_dir() / "logs")
    target_dir.mkdir(parents=True, exist_ok=True)
    log_file = target_dir / "smartlabel.log"

    root_logger = logging.getLogger("smartlabel")
    root_logger.setLevel(level)
    root_logger.handlers.clear()

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    redactor = SecretRedactingFilter()

    file_handler = RotatingFileHandler(
        log_file, maxBytes=2 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(redactor)
    root_logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(redactor)
    root_logger.addHandler(stream_handler)

    return log_file
