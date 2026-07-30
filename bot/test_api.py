from binance.client import Client
from dotenv import load_dotenv
import os

load_dotenv()

API_KEY = os.getenv("API_KEY")
API_SECRET = os.getenv("API_SECRET")

print("API Key loaded:", API_KEY is not None)
print("Secret loaded:", API_SECRET is not None)

client = Client(API_KEY, API_SECRET)

try:
    account = client.get_account()
    print("✅ API KEY IS WORKING")
    print("Account status:", account["accountType"])

except Exception as e:
    print("❌ API KEY FAILED")
    print(e)