import argparse

from bot.orders import (
    place_market_order,
    place_limit_order
)


parser = argparse.ArgumentParser(
    description="Binance Trading Bot"
)


parser.add_argument(
    "action",
    choices=["BUY", "SELL"]
)


parser.add_argument(
    "--type",
    required=True,
    choices=["MARKET", "LIMIT"]
)


parser.add_argument(
    "--quantity",
    required=True,
    type=float
)


parser.add_argument(
    "--price",
    type=float
)


args = parser.parse_args()


if args.type == "MARKET":

    place_market_order(
        args.action,
        args.quantity
    )


elif args.type == "LIMIT":

    if args.price is None:
        print(
            "Limit order requires price"
        )
    else:

        place_limit_order(
            args.action,
            args.quantity,
            args.price
        )