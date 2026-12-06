"""Data access for the Project 4 market-regime study.

Everything here reads the small frozen snapshots in ``data/seed`` so the page
and the report work offline.  The acquisition script that produced them is
``scripts/acquire_market.py`` (network + Tushare token, never committed).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SEED = ROOT / "data" / "seed"
CONFIG_PATH = ROOT / "config" / "p4_config.json"


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _parse_dates(frame: pd.DataFrame) -> pd.DataFrame:
    """Parse Tushare's 8-digit dates without the nanosecond-string trap."""
    for column in ("trade_date", "date"):
        if column not in frame.columns:
            continue
        values = frame[column].astype(str)
        if values.str.fullmatch(r"\d{8}").all():
            frame[column] = pd.to_datetime(values, format="%Y%m%d", errors="coerce")
        else:
            frame[column] = pd.to_datetime(values, errors="coerce")
        if column == "trade_date":
            frame["date"] = frame["trade_date"]
    return frame


def _read(name: str) -> pd.DataFrame:
    path = SEED / name
    if not path.exists():
        return pd.DataFrame()
    frame = pd.read_csv(path, encoding="utf-8-sig")
    return _parse_dates(frame)


def load_index() -> pd.DataFrame:
    frame = _read("index_daily.csv")
    for column in ("open", "high", "low", "close", "pre_close", "pct_chg", "amount"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.sort_values(["name", "date"])


def load_index_valuation() -> pd.DataFrame:
    frame = _read("index_valuation.csv")
    for column in ("pe", "pb", "turnover_rate", "total_mv", "float_mv"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.sort_values(["name", "date"])


def load_breadth() -> pd.DataFrame:
    frame = _read("breadth_daily.csv")
    numeric = [c for c in frame.columns if c not in ("trade_date", "date")]
    for column in numeric:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.sort_values("date")


def load_sector_daily() -> pd.DataFrame:
    frame = _read("sector_daily.csv")
    for column in ("mean_pct", "median_pct", "up_ratio", "amount_billion", "n"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.sort_values(["date", "l1_name"])


def load_snapshot(day: str) -> pd.DataFrame:
    frame = _read(f"snapshot_{day.replace('-', '')}.csv")
    for column in ("close", "pct_chg", "turnover_rate", "pe", "pb",
                   "total_mv", "circ_mv", "amount"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame


def load_margin() -> pd.DataFrame:
    """Total margin balance, with missing exchange rows forward-filled.

    Tushare sometimes publishes SSE before SZSE on the newest date; summing the
    raw rows would silently halve the total, so pivot by exchange first.
    """
    frame = _read("margin_daily.csv")
    for column in ("rzye", "rzmre", "rzche", "rqye", "rzrqye"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    pivot = frame.pivot_table(index="date", columns="exchange_id", values="rzye", aggfunc="sum")
    pivot = pivot.sort_index().ffill()
    total = pd.DataFrame({"rzye": pivot.sum(axis=1)}).reset_index()
    total["n_exchanges"] = pivot.notna().sum(axis=1).values
    total["rzye_tn"] = total["rzye"] / 1e12
    return total.sort_values("date")


def load_northbound() -> pd.DataFrame:
    frame = _read("northbound_daily.csv")
    for column in ("north_money", "hgt", "sgt"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame["north_yi"] = frame["north_money"] / 1e4  # 万元 -> 亿元
    return frame.sort_values("date")


def load_etf_shares() -> pd.DataFrame:
    frame = _read("etf_shares.csv")
    frame["fd_share"] = pd.to_numeric(frame["fd_share"], errors="coerce")
    return frame.sort_values(["name", "date"])


def load_global() -> pd.DataFrame:
    frame = _read("global_daily.csv")
    for column in ("open", "close", "high", "low", "pre_close", "pct_chg"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.sort_values(["name", "date"])


def load_us_yields() -> pd.DataFrame:
    frame = _read("us_yields.csv")
    for column in frame.columns:
        if column not in ("date",):
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)


def load_fx() -> pd.DataFrame:
    frame = _read("fx_usdcnh.csv")
    for column in ("bid_open", "bid_close", "bid_high", "bid_low"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)


def load_shibor() -> pd.DataFrame:
    frame = _read("shibor.csv")
    for column in frame.columns:
        if column not in ("date",):
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)


def load_case_stocks() -> pd.DataFrame:
    frame = _read("case_stocks_daily.csv")
    for column in ("open", "high", "low", "close", "pre_close", "pct_chg",
                   "vol", "amount", "adj_factor", "close_adj"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.sort_values(["ts_code", "date"])


def load_stock_meta() -> pd.DataFrame:
    return _read("stock_basic.csv")


def load_stock_sector() -> pd.DataFrame:
    return _read("stock_sector.csv")


def load_events() -> pd.DataFrame:
    frame = _read("events.csv")
    if "date" not in frame.columns and "trade_date" in frame.columns:
        frame["date"] = pd.to_datetime(frame["trade_date"], errors="coerce")
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    return frame.sort_values("date").reset_index(drop=True)


def load_sources() -> list[dict]:
    path = SEED / "sources.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def load_pmi() -> pd.DataFrame:
    frame = _read("macro_pmi.csv")
    frame["month"] = frame["month"].astype(str)
    return frame


def load_metadata() -> dict:
    path = SEED / "metadata.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def index_series(name: str) -> pd.Series:
    frame = load_index()
    part = frame[frame["name"] == name].set_index("date")["close"]
    return part[~part.index.duplicated()].sort_index()


def trading_days(start: str, end: str) -> pd.DatetimeIndex:
    frame = load_index()
    part = frame[(frame["date"] >= pd.Timestamp(start)) & (frame["date"] <= pd.Timestamp(end))]
    return pd.DatetimeIndex(sorted(part["date"].unique()))


def nearest_trade_date(day) -> pd.Timestamp:
    days = trading_days("2026-01-01", "2026-12-31")
    target = pd.Timestamp(day)
    prior = days[days <= target]
    return prior[-1] if len(prior) else days[0]
