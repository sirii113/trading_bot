"""Exchange client factory preserving compatibility while enforcing Spot/Futures separation."""

from config.settings import AccountMode, MarketType, get_settings
from database.db import get_db
from exchange.factory import get_exchange_adapter


def get_client(
    account_mode: AccountMode = AccountMode.FUTURES_TESTNET,
    market_type: MarketType = MarketType.FUTURES,
):
    """Return a strictly scoped Spot or USD-M Futures exchange adapter."""
    settings = get_settings()
    return get_exchange_adapter(
        account_mode=account_mode,
        market_type=market_type,
        db=get_db(),
        settings=settings,
    )
