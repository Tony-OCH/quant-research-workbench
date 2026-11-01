from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "data" / "seed"
DAILY_FILE = SEED / "market_daily.csv"


def load_daily(path: Path = DAILY_FILE) -> pd.DataFrame:
    """Load the frozen long-form daily price snapshot."""
    frame = pd.read_csv(path, parse_dates=["date"])
    required = {"date", "asset", "price", "source"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"Missing daily data columns: {sorted(missing)}")
    if frame[["date", "asset"]].duplicated().any():
        raise ValueError("Daily snapshot contains duplicate date/asset rows")
    if (frame["price"] <= 0).any():
        raise ValueError("Prices must be strictly positive")
    return frame.sort_values(["asset", "date"]).reset_index(drop=True)


def load_weekly_prices(path: Path = DAILY_FILE) -> pd.DataFrame:
    """Resample every market independently to Friday observations, then align."""
    daily = load_daily(path)
    series = {}
    for asset, group in daily.groupby("asset", sort=False):
        weekly = group.set_index("date")["price"].sort_index().resample("W-FRI").last()
        series[asset] = weekly
    prices = pd.DataFrame(series).dropna()
    expected = {"gold_usd", "equity_local", "fx_local_per_usd"}
    missing = expected.difference(prices.columns)
    if missing:
        raise ValueError(f"Missing assets: {sorted(missing)}")
    return prices.loc[:, ["gold_usd", "equity_local", "fx_local_per_usd"]]


def weekly_log_returns(prices: pd.DataFrame | None = None) -> pd.DataFrame:
    prices = load_weekly_prices() if prices is None else prices
    returns = np.log(prices).diff().dropna()
    returns.columns = ["gold", "equity", "fx"]
    return returns


def data_quality_summary(path: Path = DAILY_FILE) -> pd.DataFrame:
    daily = load_daily(path)
    rows = []
    for asset, group in daily.groupby("asset"):
        rows.append(
            {
                "asset": asset,
                "start": group["date"].min().date().isoformat(),
                "end": group["date"].max().date().isoformat(),
                "daily_rows": len(group),
                "missing_price": int(group["price"].isna().sum()),
                "source": group["source"].iloc[0],
            }
        )
    return pd.DataFrame(rows)
