"""Compatibility wrapper around config.logging_config and config.settings."""

from config.logging_config import configure_logging
from config.settings import get_settings

_settings = get_settings()
API_KEY = _settings.futures_testnet_api_key
API_SECRET = _settings.futures_testnet_api_secret
TESTNET = True
SYMBOL = _settings.default_symbol

__all__ = ["API_KEY", "API_SECRET", "SYMBOL", "TESTNET", "configure_logging"]
