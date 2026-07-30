from binance.client import Client
from bot.logging_config import API_KEY, API_SECRET, TESTNET


def get_client():

    if not API_KEY or not API_SECRET:
        raise Exception(
            "API_KEY or API_SECRET missing in .env file"
        )

    client = Client(
        API_KEY,
        API_SECRET
    )

    if TESTNET:
        client.API_URL = (
            "https://testnet.binance.vision/api"
        )

    return client