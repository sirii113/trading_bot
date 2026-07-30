from binance.client import Client
from dotenv import load_dotenv
import os

load_dotenv()

client = Client(
    os.getenv("API_KEY"),
    os.getenv("API_SECRET")
)

account = client.get_account()

print("Account connected ✅")

for coin in account["balances"]:
    print(
        coin["asset"],
        "Free:",
        coin["free"],
        "Locked:",
        coin["locked"]
    )