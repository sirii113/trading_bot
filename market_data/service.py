"""Binance public market data client with validation, caching, rate-limit backoff, and retries."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx
import pandas as pd

from config.settings import (
    PUBLIC_FUTURES_MARKET_REST_URL,
    PUBLIC_MARKET_REST_URL,
    MarketType,
)

logger = logging.getLogger("tradepilot.market_data")

SUPPORTED_SYMBOLS = [
    "BTCUSDT",
    "ETHUSDT",
    "SOLUSDT",
    "BNBUSDT",
    "XRPUSDT",
    "ADAUSDT",
    "DOGEUSDT",
    "AVAXUSDT",
]

SUPPORTED_TIMEFRAMES = ["1m", "5m", "15m", "1h", "4h", "1d"]


class MarketDataError(Exception):
    """Raised when real market data cannot be fetched or fails validation."""


@dataclass
class _CacheEntry:
    value: Any
    expires_at: float


class MarketDataService:
    """Fetches, validates, and caches real OHLCV and ticker data from Binance public APIs."""

    def __init__(
        self,
        http_client: httpx.Client | None = None,
        cache_ttl_seconds: float = 10.0,
        max_retries: int = 3,
    ) -> None:
        self._client = http_client or httpx.Client(timeout=10.0)
        self._cache_ttl = cache_ttl_seconds
        self._max_retries = max_retries
        self._cache: dict[str, _CacheEntry] = {}

    def _get_cached(self, key: str) -> Any | None:
        entry = self._cache.get(key)
        if entry and entry.expires_at > time.monotonic():
            return entry.value
        return None

    def _set_cached(self, key: str, value: Any, ttl: float | None = None) -> None:
        self._cache[key] = _CacheEntry(
            value=value,
            expires_at=time.monotonic() + (ttl if ttl is not None else self._cache_ttl),
        )

    def _request_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        last_exc: Exception | None = None
        for attempt in range(self._max_retries):
            try:
                resp = self._client.get(url, params=params)
                if resp.status_code in (418, 429):
                    retry_after = float(resp.headers.get("Retry-After", 1.5 * (attempt + 1)))
                    logger.warning("Rate limited by Binance (%s). Backing off %.2fs.", resp.status_code, retry_after)
                    time.sleep(min(retry_after, 5.0))
                    continue
                resp.raise_for_status()
                return resp.json()
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                backoff = 0.4 * (2**attempt)
                logger.warning("Market data request attempt %d failed: %s", attempt + 1, exc)
                if attempt < self._max_retries - 1:
                    time.sleep(backoff)
        raise MarketDataError(f"Failed to fetch market data from {url}: {last_exc}")

    @staticmethod
    def validate_symbol(symbol: str) -> str:
        clean = symbol.strip().upper()
        if not clean or not clean.isalnum():
            raise MarketDataError(f"Invalid symbol: {symbol}")
        return clean

    @staticmethod
    def validate_timeframe(timeframe: str) -> str:
        tf = timeframe.strip()
        if tf not in SUPPORTED_TIMEFRAMES:
            raise MarketDataError(f"Unsupported timeframe '{timeframe}'. Choose from {SUPPORTED_TIMEFRAMES}")
        return tf

    @staticmethod
    def validate_ohlcv_df(df: pd.DataFrame) -> pd.DataFrame:
        if df.empty:
            raise MarketDataError("OHLCV dataset is empty.")
        required = ["timestamp", "open", "high", "low", "close", "volume"]
        for col in required:
            if col not in df.columns:
                raise MarketDataError(f"Missing OHLCV column: {col}")
            if df[col].isna().any():
                raise MarketDataError(f"OHLCV column '{col}' contains NaN values.")

        invalid_hl = (df["high"] < df["low"]).any()
        invalid_ho = (df["high"] < df["open"]).any()
        invalid_hc = (df["high"] < df["close"]).any()
        invalid_lo = (df["low"] > df["open"]).any()
        invalid_lc = (df["low"] > df["close"]).any()
        invalid_vol = (df["volume"] < 0).any()
        if any([invalid_hl, invalid_ho, invalid_hc, invalid_lo, invalid_lc, invalid_vol]):
            raise MarketDataError("OHLCV integrity check failed (high/low/volume invariant violated).")

        if not df["timestamp"].is_monotonic_increasing:
            df = df.sort_values("timestamp").reset_index(drop=True)
        return df

    def get_klines(
        self,
        symbol: str,
        timeframe: str = "1h",
        limit: int = 200,
        market_type: MarketType = MarketType.SPOT,
        start_time_ms: int | None = None,
        end_time_ms: int | None = None,
    ) -> pd.DataFrame:
        sym = self.validate_symbol(symbol)
        tf = self.validate_timeframe(timeframe)
        limit = max(10, min(int(limit), 1000))
        cache_key = f"klines:{market_type.value}:{sym}:{tf}:{limit}:{start_time_ms}:{end_time_ms}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached.copy()

        base = PUBLIC_FUTURES_MARKET_REST_URL if market_type == MarketType.FUTURES else PUBLIC_MARKET_REST_URL
        params: dict[str, Any] = {"symbol": sym, "interval": tf, "limit": limit}
        if start_time_ms is not None:
            params["startTime"] = start_time_ms
        if end_time_ms is not None:
            params["endTime"] = end_time_ms

        raw = self._request_json(f"{base}/klines", params=params)
        rows = [
            {
                "timestamp": int(k[0]),
                "open": float(k[1]),
                "high": float(k[2]),
                "low": float(k[3]),
                "close": float(k[4]),
                "volume": float(k[5]),
                "close_time": int(k[6]),
            }
            for k in raw
        ]
        df = self.validate_ohlcv_df(pd.DataFrame(rows))
        self._set_cached(cache_key, df, ttl=self._cache_ttl)
        return df.copy()

    def get_ticker_price(self, symbol: str, market_type: MarketType = MarketType.SPOT) -> float:
        sym = self.validate_symbol(symbol)
        cache_key = f"price:{market_type.value}:{sym}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return float(cached)

        base = PUBLIC_FUTURES_MARKET_REST_URL if market_type == MarketType.FUTURES else PUBLIC_MARKET_REST_URL
        data = self._request_json(f"{base}/ticker/price", params={"symbol": sym})
        price = float(data["price"])
        if price <= 0:
            raise MarketDataError(f"Invalid price {price} returned for {sym}.")
        self._set_cached(cache_key, price, ttl=3.0)
        return price

    def get_24h_tickers(
        self, symbols: list[str] | None = None, market_type: MarketType = MarketType.SPOT
    ) -> list[dict[str, Any]]:
        target_symbols = [self.validate_symbol(s) for s in (symbols or SUPPORTED_SYMBOLS)]
        cache_key = f"24h:{market_type.value}:{','.join(target_symbols)}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return cached

        base = PUBLIC_FUTURES_MARKET_REST_URL if market_type == MarketType.FUTURES else PUBLIC_MARKET_REST_URL
        raw = self._request_json(f"{base}/ticker/24hr")
        by_sym = {item["symbol"]: item for item in raw if isinstance(item, dict) and "symbol" in item}
        result: list[dict[str, Any]] = []
        for sym in target_symbols:
            item = by_sym.get(sym)
            if not item:
                continue
            result.append(
                {
                    "symbol": sym,
                    "last_price": float(item["lastPrice"]),
                    "price_change_pct": float(item["priceChangePercent"]),
                    "high_24h": float(item["highPrice"]),
                    "low_24h": float(item["lowPrice"]),
                    "volume_24h": float(item["volume"]),
                    "quote_volume_24h": float(item["quoteVolume"]),
                }
            )
        self._set_cached(cache_key, result, ttl=5.0)
        return result


_market_service: MarketDataService | None = None


def get_market_data_service() -> MarketDataService:
    """Return singleton MarketDataService instance."""
    global _market_service
    if _market_service is None:
        _market_service = MarketDataService()
    return _market_service
