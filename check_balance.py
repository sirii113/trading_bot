"""Check account balances for Paper (default) or configured Testnet mode."""

from config.settings import AccountMode, MarketType, get_settings
from database.db import get_db
from exchange.factory import get_exchange_adapter


def main() -> None:
    settings = get_settings()
    mode = settings.default_account_mode
    market = MarketType.SPOT if mode == AccountMode.SPOT_TESTNET else MarketType.FUTURES
    adapter = get_exchange_adapter(mode, market, db=get_db(), settings=settings)
    info = adapter.get_account_info()
    print(f"Connected: {info['account_type']} ({info['endpoint']})")
    for coin in info.get("balances", []):
        print(coin["asset"], "Free:", coin["free"], "Locked:", coin["locked"])


if __name__ == "__main__":
    main()
