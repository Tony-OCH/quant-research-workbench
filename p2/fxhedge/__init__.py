"""Transparent replication tools for exchange-rate hedging research."""

from .data import load_daily, load_weekly_prices, weekly_log_returns
from .model import (
    ORIGINAL_EUROPE,
    build_asset_returns,
    conditional_expected_shortfall,
    expected_shortfall,
    optimize_es,
    rolling_backtest,
    run_core_replication,
)

__all__ = [
    "ORIGINAL_EUROPE",
    "build_asset_returns",
    "conditional_expected_shortfall",
    "expected_shortfall",
    "load_daily",
    "load_weekly_prices",
    "optimize_es",
    "rolling_backtest",
    "run_core_replication",
    "weekly_log_returns",
]
