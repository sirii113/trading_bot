"""Centralized logging configuration with automatic secret redaction."""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path

_SECRET_PATTERNS = [
    re.compile(r"(api[_-]?key|api[_-]?secret|secret|password|token|authorization)\s*[:=]\s*['\"]?([A-Za-z0-9._\-+/=]{6,})['\"]?", re.IGNORECASE),
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]+", re.IGNORECASE),
]


def redact_secret(value: str | None, visible: int = 4) -> str:
    """Return a masked representation of a sensitive string."""
    if not value:
        return ""
    if len(value) <= visible * 2:
        return "*" * len(value)
    return f"{value[:visible]}...{value[-visible:]}"


class SecretRedactingFilter(logging.Filter):
    """Logging filter that scrubs credentials and bearer tokens from log records."""

    def __init__(self, extra_secrets: list[str] | None = None) -> None:
        super().__init__()
        self._extra_secrets = [s for s in (extra_secrets or []) if s and len(s) >= 6]

    def _scrub(self, text: str) -> str:
        result = text
        for secret in self._extra_secrets:
            if secret in result:
                result = result.replace(secret, redact_secret(secret))
        for pattern in _SECRET_PATTERNS:
            result = pattern.sub(lambda m: m.group(0).replace(m.group(2), "***REDACTED***") if m.lastindex and m.lastindex >= 2 else "Bearer ***REDACTED***", result)
        return result

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._scrub(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(self._scrub(a) if isinstance(a, str) else a for a in record.args)
            elif isinstance(record.args, dict):
                record.args = {k: (self._scrub(v) if isinstance(v, str) else v) for k, v in record.args.items()}
        return True


def configure_logging(log_level: str = "INFO", log_dir: str | Path = "logs") -> logging.Logger:
    """Configure root logger with console and rotating-safe file handler."""
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    level = getattr(logging, log_level.upper(), logging.INFO)

    extra_secrets = [
        os.getenv("BINANCE_SPOT_API_KEY", ""),
        os.getenv("BINANCE_SPOT_API_SECRET", ""),
        os.getenv("BINANCE_FUTURES_API_KEY", ""),
        os.getenv("BINANCE_FUTURES_API_SECRET", ""),
        os.getenv("API_KEY", ""),
        os.getenv("API_SECRET", ""),
        os.getenv("JWT_SECRET", ""),
    ]
    redactor = SecretRedactingFilter(extra_secrets=extra_secrets)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root = logging.getLogger("tradepilot")
    root.setLevel(level)
    root.handlers.clear()

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(redactor)
    root.addHandler(stream_handler)

    file_handler = logging.FileHandler(Path(log_dir) / "tradepilot.log", encoding="utf-8")
    file_handler.setFormatter(formatter)
    file_handler.addFilter(redactor)
    root.addHandler(file_handler)

    return root
