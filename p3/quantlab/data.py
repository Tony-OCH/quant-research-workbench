from __future__ import annotations

import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
SEED = ROOT / "data" / "seed"
SECRETS = ROOT / ".streamlit" / "secrets.toml"
DEFAULT_CODES = [
    "000001.SZ", "000002.SZ", "000063.SZ", "000333.SZ", "000651.SZ",
    "000858.SZ", "002142.SZ", "002415.SZ", "002594.SZ", "300059.SZ",
    "300750.SZ", "600000.SH", "600036.SH", "600050.SH", "600276.SH",
    "600519.SH", "600900.SH", "601318.SH", "601888.SH", "603259.SH",
]
FIELDS = ["ts_code", "trade_date", "open", "close", "vol", "adj_factor"]


def load_saved_token() -> str:
    """Read only this project's private Streamlit secret."""
    if not SECRETS.exists():
        return ""
    match = re.search(r'^TUSHARE_TOKEN\s*=\s*["\']([^"\']+)["\']\s*$',
                      SECRETS.read_text(encoding="utf-8"), re.MULTILINE)
    return match.group(1).strip() if match else ""


def save_token(token: str) -> Path:
    token = token.strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,160}", token):
        raise ValueError("Token 格式不正确：请粘贴 Tushare 个人中心显示的完整 token。")
    SECRETS.parent.mkdir(parents=True, exist_ok=True)
    temporary = SECRETS.with_suffix(".tmp")
    temporary.write_text(f'TUSHARE_TOKEN = "{token}"\n', encoding="utf-8")
    os.replace(temporary, SECRETS)
    return SECRETS


def tushare_call(token: str, api: str, params: dict, fields: str = "", retries: int = 3) -> pd.DataFrame:
    error = None
    for attempt in range(retries):
        try:
            response = requests.post(
                "https://api.tushare.pro",
                json={"api_name": api, "token": token, "params": params, "fields": fields},
                timeout=45,
            )
            response.raise_for_status()
            payload = response.json()
            if payload.get("code") != 0:
                message = payload.get("msg", "unknown error")
                if "token" in message.lower() or "权限" in message:
                    raise RuntimeError(f"Tushare {api}: {message}")
                raise RuntimeError(f"Tushare {api}: {message}")
            data = payload.get("data") or {}
            return pd.DataFrame(data.get("items") or [], columns=data.get("fields") or [])
        except (requests.RequestException, ValueError) as exc:
            error = exc
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Tushare {api} 请求失败：{error}")


def test_token(token: str) -> dict:
    end = date.today()
    start = end - timedelta(days=30)
    calendar = tushare_call(token.strip(), "trade_cal", {
        "exchange": "SSE", "start_date": start.strftime("%Y%m%d"), "end_date": end.strftime("%Y%m%d")
    }, "cal_date,is_open", retries=2)
    return {"valid": not calendar.empty, "rows": len(calendar), "api": "trade_cal"}


def sync_tushare(token: str, start: str, end: str, codes: list[str], progress=None) -> Path:
    """Pull one symbol per request; write a snapshot only after all calls succeed."""
    if not token:
        raise ValueError("请设置 TUSHARE_TOKEN 或在侧边栏输入 token。")
    if not codes or len(set(codes)) != len(codes):
        raise ValueError("股票代码不能为空或重复。")
    start_date, end_date = pd.Timestamp(start), pd.Timestamp(end)
    if start_date >= end_date:
        raise ValueError("结束日期必须晚于开始日期。")
    args = {"start_date": start_date.strftime("%Y%m%d"), "end_date": end_date.strftime("%Y%m%d")}
    calendar = tushare_call(token, "trade_cal", {"exchange": "SSE", **args}, "cal_date,is_open")
    if calendar.empty or not (calendar["is_open"].astype(str) == "1").any():
        raise ValueError("所选时间段没有交易日。")
    bars, factors = [], []
    total = len(codes)
    for index, code in enumerate(codes, start=1):
        if progress:
            progress(index - 1, total, code)
        bars.append(tushare_call(token, "daily", {"ts_code": code, **args}, "ts_code,trade_date,open,close,vol"))
        factors.append(tushare_call(token, "adj_factor", {"ts_code": code, **args}, "ts_code,trade_date,adj_factor"))
        if progress:
            progress(index, total, code)
    prices = pd.concat(bars, ignore_index=True)
    adjustment = pd.concat(factors, ignore_index=True)
    if prices.empty or adjustment.empty:
        raise ValueError("行情或复权因子为空；未覆盖日期/权限不足时请缩小范围。")
    merged = prices.merge(adjustment, on=["ts_code", "trade_date"], how="left", validate="one_to_one")
    if merged["adj_factor"].isna().any():
        raise ValueError("存在缺失的复权因子，拒绝生成不完整快照。")
    RAW.mkdir(parents=True, exist_ok=True)
    path = RAW / "tushare_daily.csv"
    merged.to_csv(path.with_suffix(".tmp"), index=False)
    os.replace(path.with_suffix(".tmp"), path)
    metadata = {
        "source": "Tushare Pro daily + adj_factor + trade_cal", "sample": False,
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "start": start, "end": end, "codes": codes, "rows": len(merged),
        "price_unit": "CNY/share", "volume_unit": "100 shares (lot)",
        "reference_date": str(merged["trade_date"].max()),
        "data_version": "tushare-pro-snapshot-v1",
    }
    (RAW / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def demo_data() -> tuple[pd.DataFrame, dict]:
    """Deterministic synthetic bars, never presented as observed market data."""
    rng = np.random.default_rng(20260927)
    dates = pd.bdate_range("2023-01-02", periods=520)
    rows = []
    for i, code in enumerate(DEFAULT_CODES):
        drift = (i % 5 - 2) * 0.00009
        shocks = rng.normal(drift, 0.016 + (i % 4) * 0.002, len(dates))
        close = (12 + i * 4) * np.exp(np.cumsum(shocks))
        open_ = close * np.exp(rng.normal(0, 0.006, len(dates)))
        factor = np.ones(len(dates))
        if i % 7 == 0:
            factor[260:] = 2
            close[260:] /= 2
            open_[260:] /= 2
        for d, o, c, a in zip(dates, open_, close, factor):
            rows.append((code, d.strftime("%Y%m%d"), o, c, float(rng.integers(2000, 90000)), a))
    return pd.DataFrame(rows, columns=FIELDS), {
        "source": "确定性模拟数据（仅用于界面及流程演示）", "sample": True,
        "start": str(dates.min().date()), "end": str(dates.max().date()),
        "codes": DEFAULT_CODES, "rows": len(rows), "reference_date": dates.max().strftime("%Y%m%d"),
        "price_unit": "模拟价格", "volume_unit": "模拟手数", "data_version": "demo-seed-20260927",
    }


def load_snapshot(seed_only: bool = False) -> tuple[pd.DataFrame, dict]:
    path = SEED / "tushare_daily.csv" if seed_only else RAW / "tushare_daily.csv"
    metadata_path = SEED / "metadata.json" if seed_only else RAW / "metadata.json"
    if not seed_only and not path.exists():
        path = SEED / "tushare_daily.csv"
        metadata_path = SEED / "metadata.json"
    if path.exists() and metadata_path.exists():
        return pd.read_csv(path, dtype={"trade_date": str}), json.loads(metadata_path.read_text(encoding="utf-8"))
    return demo_data()


def clean_prices(raw: pd.DataFrame, metadata: dict) -> tuple[pd.DataFrame, dict]:
    required = set(FIELDS)
    if not required.issubset(raw.columns):
        raise ValueError(f"缺少字段: {sorted(required - set(raw.columns))}")
    df = raw.copy()
    duplicates = int(df.duplicated(["trade_date", "ts_code"]).sum())
    df["date"] = pd.to_datetime(df["trade_date"].astype(str), format="%Y%m%d", errors="coerce")
    for col in ["open", "close", "vol", "adj_factor"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    invalid = df["date"].isna() | df[["open", "close", "adj_factor"]].isna().any(axis=1)
    invalid |= (df[["open", "close", "adj_factor"]] <= 0).any(axis=1)
    invalid |= df["vol"].isna() | (df["vol"] < 0)
    invalid_count = int(invalid.sum())
    df = df.loc[~invalid].drop_duplicates(["date", "ts_code"], keep="last").sort_values(["ts_code", "date"])
    if df.empty:
        raise ValueError("清洗后没有有效记录。")
    reference = df.groupby("ts_code")["adj_factor"].transform("last")
    df["open_adj"] = df["open"] * df["adj_factor"] / reference
    df["close_adj"] = df["close"] * df["adj_factor"] / reference
    df["asset"] = df["ts_code"]
    expected = len(df["asset"].unique()) * len(df["date"].unique())
    quality = {
        "source": metadata["source"], "raw_rows": len(raw), "clean_rows": len(df),
        "duplicate_keys": duplicates, "invalid_rows": invalid_count,
        "missing_asset_dates": expected - len(df), "coverage": len(df) / expected if expected else 0,
        "assets": df["asset"].nunique(), "dates": df["date"].nunique(),
        "start": str(df["date"].min().date()), "end": str(df["date"].max().date()),
        "reference_date": metadata.get("reference_date"), "sample": metadata.get("sample", False),
    }
    PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_csv(PROCESSED / "prices.csv", index=False)
    (PROCESSED / "quality.json").write_text(json.dumps(quality, ensure_ascii=False, indent=2), encoding="utf-8")
    return df, quality


# ---------------------------------------------------------------------------
# Project 3 extension: merge the frozen Tushare daily_basic turnover snapshot
# into the unchanged Project 1 price panel.  P1's own pipeline never touches
# these functions, so the P1 page remains reproducible on its own.
# ---------------------------------------------------------------------------

BASIC = SEED / "daily_basic.csv"
BASIC_METADATA = SEED / "daily_basic_metadata.json"
TURNOVER_COLUMNS = ["turnover_rate", "turnover_rate_f", "volume_ratio",
                    "float_share", "free_share", "circ_mv", "total_mv"]


def load_turnover_snapshot() -> tuple[pd.DataFrame, dict]:
    """Load the frozen daily_basic snapshot (read-only; no network needed)."""
    if not BASIC.exists():
        raise FileNotFoundError(
            f"缺少换手率快照 {BASIC}；请运行 python acquire_turnover.py 生成。")
    metadata = json.loads(BASIC_METADATA.read_text(encoding="utf-8")) if BASIC_METADATA.exists() else {}
    frame = pd.read_csv(BASIC, dtype={"trade_date": str})
    frame["date"] = pd.to_datetime(frame["trade_date"].astype(str), format="%Y%m%d", errors="coerce")
    frame["asset"] = frame["ts_code"].astype(str)
    for column in TURNOVER_COLUMNS:
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = (frame.dropna(subset=["date", "asset"])
             .drop_duplicates(["asset", "date"], keep="last")
             .sort_values(["asset", "date"]))
    return frame, metadata


def merge_turnover(prices: pd.DataFrame, turnover: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Left-join turnover fields on (asset, date); report coverage explicitly."""
    available = [column for column in TURNOVER_COLUMNS if column in turnover.columns]
    right = turnover[["asset", "date", *available]].copy()
    merged = prices.merge(right, on=["asset", "date"], how="left",
                          validate="one_to_one", suffixes=("", "_basic"))
    matched = int(merged["turnover_rate_f"].notna().sum()) if "turnover_rate_f" in merged else 0
    quality = {
        "rows": len(merged),
        "matched": matched,
        "coverage": matched / len(merged) if len(merged) else 0.0,
        "null_turnover_rate_f": int(len(merged) - matched),
        "assets": int(merged["asset"].nunique()),
        "dates": int(merged["date"].nunique()),
        "start": str(merged["date"].min().date()),
        "end": str(merged["date"].max().date()),
        "columns": available,
    }
    return merged, quality


def load_panel(seed_only: bool = True):
    """One call for the full P3 panel: P1 prices + real turnover fields.

    Returns (panel, price_quality, turnover_quality, price_metadata, turnover_metadata).
    Everything is read from the frozen in-repo snapshots; no token is required.
    """
    raw, metadata = load_snapshot(seed_only=seed_only)
    prices, quality = clean_prices(raw, metadata)
    turnover, turnover_metadata = load_turnover_snapshot()
    panel, turnover_quality = merge_turnover(prices, turnover)
    if turnover_quality["coverage"] < 0.99:
        raise ValueError(
            f"换手率快照覆盖率只有 {turnover_quality['coverage']:.2%}，低于 99% 阈值。")
    return panel, quality, turnover_quality, metadata, turnover_metadata
