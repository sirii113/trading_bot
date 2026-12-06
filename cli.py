"""TradePilot AI CLI for safe Paper, Spot Testnet, and USD-M Futures Testnet orders."""

from __future__ import annotations

import argparse
import json
import sys

from bot.orders import place_limit_order, place_market_order
from config.logging_config import configure_logging
from config.settings import AccountMode, MarketType


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="TradePilot AI Trading CLI (Paper Trading by default)"
    )
    parser.add_argument("--symbol", default="BTCUSDT", help="Trading pair symbol (e.g. BTCUSDT)")
    parser.add_argument("--side", required=True, choices=["BUY", "SELL"], help="Order side")
    parser.add_argument(
        "--type",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT"],
        help="Order type",
    )
    parser.add_argument("--quantity", required=True, type=float, help="Order quantity (> 0)")
    parser.add_argument("--price", type=float, default=None, help="Limit price (> 0 for LIMIT)")
    parser.add_argument(
        "--mode",
        default="paper",
        choices=["paper", "spot_testnet", "futures_testnet"],
        help="Account mode (default: paper)",
    )
    parser.add_argument(
        "--market",
        default="futures",
        choices=["spot", "futures"],
        help="Market type (default: futures)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.quantity <= 0:
        print("Error: --quantity must be greater than 0.", file=sys.stderr)
        return 1
    if args.order_type == "LIMIT" and (args.price is None or args.price <= 0):
        print("Error: LIMIT order requires --price > 0.", file=sys.stderr)
        return 1

    mode = AccountMode(args.mode)
    market = MarketType(args.market)
    try:
        if args.order_type == "MARKET":
            result = place_market_order(
                side=args.side,
                quantity=args.quantity,
                symbol=args.symbol,
                account_mode=mode,
                market_type=market,
            )
        else:
            result = place_limit_order(
                side=args.side,
                quantity=args.quantity,
                price=args.price,
                symbol=args.symbol,
                account_mode=mode,
                market_type=market,
            )
        print(json.dumps(result, indent=2, default=str))
        return 0
    except Exception as exc:
        print(f"Order error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
