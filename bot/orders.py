from binance.client import Client
from bot.logging_config import API_KEY, API_SECRET, SYMBOL


def get_client():
    if not API_KEY or not API_SECRET:
        raise Exception("API_KEY or API_SECRET missing")

    return Client(API_KEY, API_SECRET)


def place_market_order(side, quantity):

    client = get_client()

    order = client.create_order(
        symbol=SYMBOL,
        side=side,
        type="MARKET",
        quantity=quantity
    )

    return order


def place_limit_order(side, quantity, price):

    client = get_client()

    order = client.create_order(
        symbol=SYMBOL,
        side=side,
        type="LIMIT",
        timeInForce="GTC",
        quantity=quantity,
        price=price
    )

    return order