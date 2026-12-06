"""Trading strategy engine package."""

from strategies.engine import (
    STRATEGY_REGISTRY,
    StrategySignal,
    evaluate_strategy,
    generate_signal_series,
    list_strategies,
)

__all__ = [
    "STRATEGY_REGISTRY",
    "StrategySignal",
    "evaluate_strategy",
    "generate_signal_series",
    "list_strategies",
]
