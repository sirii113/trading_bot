"""Quick Spot Testnet & USD-M Futures Testnet connectivity check."""

from config.settings import AccountMode, MarketType, get_settings
from database.db import get_db
from exchange.factory import get_exchange_adapter


def main() -> None:
    settings = get_settings()
    db = get_db()
    for mode, market in (
        (AccountMode.SPOT_TESTNET, MarketType.SPOT),
        (AccountMode.FUTURES_TESTNET, MarketType.FUTURES),
    ):
        try:
            adapter = get_exchange_adapter(mode, market, db=db, settings=settings)
            adapter.ping()
            print(f"OK: {mode.value} ({adapter.base_url}) connected")
        except Exception as exc:
            print(f"WARN: {mode.value} check skipped/failed: {exc}")


if __name__ == "__main__":
    main()
