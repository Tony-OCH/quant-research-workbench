"""Project 4 market data acquisition.

Pulls the frozen snapshots used by the "why did A-shares fall over the last three
months" study from Tushare Pro, then reduces the full-market daily data to the
small committed aggregates in ``data/seed``.  A token is read from the
environment or from the private (git-ignored) Project 1 secrets file; it is
never printed or written into the repository.

Run from the repository root::

    python p4/scripts/acquire_market.py

The raw per-day market files are intentionally *not* kept: the analysis only
needs the aggregates, the index series and a few stock snapshots, which keeps
the public repository small and the page fast.
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
CONFIG = json.loads((ROOT / "config" / "p4_config.json").read_text(encoding="utf-8"))
AS_OF = CONFIG["as_of"]
HISTORY_START = CONFIG["history_start"]
WINDOW_START = CONFIG["window_start"]
SEED = ROOT / "data" / "seed"
RAW = ROOT / "data" / "raw"
SEED.mkdir(parents=True, exist_ok=True)
RAW.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://api.tushare.pro"


def _token() -> str:
    token = os_environ_token()
    if token:
        return token
    for candidate in (REPO / "p1" / ".streamlit" / "secrets.toml",
                      ROOT / ".streamlit" / "secrets.toml"):
        if candidate.exists():
            match = re.search(r'TUSHARE_TOKEN\s*=\s*["\']([^"\']+)["\']',
                              candidate.read_text(encoding="utf-8"))
            if match:
                return match.group(1).strip()
    raise SystemExit("TUSHARE_TOKEN not found in environment or p1/.streamlit/secrets.toml")


def os_environ_token() -> str:
    import os
    return os.environ.get("TUSHARE_TOKEN", "").strip()


TOKEN = _token()
RATE = float(CONFIG.get("rate_limit_seconds", 0.12))


def api(name: str, params: dict, fields: str = "", retries: int = 6) -> pd.DataFrame:
    """One Tushare call with retry/backoff; returns an empty frame on no data."""
    last = ""
    for attempt in range(retries):
        try:
            response = requests.post(
                BASE_URL,
                json={"api_name": name, "token": TOKEN, "params": params, "fields": fields},
                timeout=90,
            )
            payload = response.json()
            if payload.get("code") == 0:
                data = payload.get("data") or {}
                frame = pd.DataFrame(data.get("items") or [], columns=data.get("fields") or [])
                time.sleep(RATE)
                return frame
            last = str(payload.get("msg", ""))
            if any(word in last for word in ("频率", "每分钟", "超过", "限制")):
                time.sleep(20 * (attempt + 1))
                continue
            raise RuntimeError(f"{name}: {last}")
        except (requests.RequestException, ValueError) as exc:
            last = repr(exc)
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"{name} failed after {retries} attempts: {last}")


def trade_dates(start: str, end: str) -> list[str]:
    cal = api("trade_cal", {"exchange": "SSE", "start_date": start.replace("-", ""),
                            "end_date": end.replace("-", "")}, "cal_date,is_open")
    cal = cal[cal["is_open"].astype(str) == "1"]
    return sorted(cal["cal_date"].astype(str).tolist())


def save(frame: pd.DataFrame, name: str) -> None:
    path = SEED / name
    frame.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"  wrote {name}: {len(frame)} rows")


def pull_indices() -> None:
    frames = []
    for code, name in CONFIG["indices"].items():
        frame = api("index_daily", {"ts_code": code, "start_date": CONFIG["peak_window_start"].replace("-", ""),
                                    "end_date": AS_OF.replace("-", "")},
                    "ts_code,trade_date,open,high,low,close,pre_close,change,pct_chg,vol,amount")
        if frame.empty:
            print(f"  !! no index data for {code} {name}")
            continue
        frame["name"] = name
        frames.append(frame)
    all_frames = pd.concat(frames, ignore_index=True)
    all_frames.to_csv(SEED / "index_daily.csv", index=False, encoding="utf-8-sig")
    print(f"  wrote index_daily.csv: {len(all_frames)} rows")

    valuation = []
    for code in CONFIG["valuation_indices"]:
        frame = api("index_dailybasic", {"ts_code": code, "start_date": "20190101",
                                         "end_date": AS_OF.replace("-", "")},
                    "ts_code,trade_date,pe,pb,turnover_rate,total_mv,float_mv")
        frame["name"] = CONFIG["indices"].get(code, code)
        valuation.append(frame)
    save(pd.concat(valuation, ignore_index=True), "index_valuation.csv")


def pull_global() -> None:
    frames = []
    for code, name in CONFIG["global_codes"].items():
        frame = api("index_global", {"ts_code": code, "start_date": "20260101",
                                     "end_date": AS_OF.replace("-", "")},
                    "ts_code,trade_date,open,close,high,low,pre_close,pct_chg,vol")
        if frame.empty:
            continue
        frame["name"] = name
        frames.append(frame)
    save(pd.concat(frames, ignore_index=True), "global_daily.csv")

    yields = api("us_tycr", {"start_date": "20260101", "end_date": AS_OF.replace("-", "")})
    save(yields, "us_yields.csv")

    fx = api("fx_daily", {"ts_code": "USDCNH.FXCM", "start_date": "20260101",
                          "end_date": AS_OF.replace("-", "")},
             "ts_code,trade_date,bid_open,bid_close,bid_high,bid_low")
    save(fx, "fx_usdcnh.csv")

    shibor = api("shibor", {"start_date": "20260101", "end_date": AS_OF.replace("-", "")})
    save(shibor, "shibor.csv")


def pull_flow_data() -> None:
    start, end = "2026-01-01".replace("-", ""), AS_OF.replace("-", "")
    margin = api("margin", {"start_date": start, "end_date": end})
    save(margin, "margin_daily.csv")

    hsgt = api("moneyflow_hsgt", {"start_date": start, "end_date": end})
    save(hsgt, "northbound_daily.csv")

    frames = []
    for code, name in CONFIG["etf_codes"].items():
        frame = api("fund_share", {"ts_code": code, "start_date": start, "end_date": end},
                    "ts_code,trade_date,fd_share,fund_type,market")
        if frame.empty:
            continue
        frame["name"] = name
        frames.append(frame)
    save(pd.concat(frames, ignore_index=True), "etf_shares.csv")


def pull_stock_basic() -> tuple[pd.DataFrame, pd.DataFrame]:
    basic = api("stock_basic", {"exchange": "", "list_status": "L"},
                "ts_code,symbol,name,area,industry,market,exchange,list_date")
    save(basic, "stock_basic.csv")

    members = api("index_member_all", {}, "l1_code,l1_name,ts_code,name,in_date,out_date,is_new")
    members = members[(members["is_new"] == "Y") & (members["out_date"].isna())]
    members = members[["ts_code", "l1_code", "l1_name"]].drop_duplicates("ts_code", keep="last")
    save(members, "sw_members.csv")

    sector = basic[["ts_code", "name", "industry", "market", "exchange", "list_date"]].merge(
        members, on="ts_code", how="left")
    sector["l1_name"] = sector["l1_name"].fillna("未分类")
    save(sector, "stock_sector.csv")
    return basic, sector


def _share_above(frame: pd.DataFrame, reference: pd.Series) -> float:
    valid = reference.notna()
    if not valid.any():
        return float("nan")
    return float((frame.loc[valid, "close"] > reference[valid]).mean() * 100)


def _share_below(frame: pd.DataFrame, reference: pd.Series) -> float:
    valid = reference.notna()
    if not valid.any():
        return float("nan")
    return float((frame.loc[valid, "close"] <= reference[valid]).mean() * 100)


def _limit_ratio(market: str, name: str) -> float:
    is_st = "ST" in str(name).upper()
    if market == "北交所":
        return 0.30
    if market in ("创业板", "科创板"):
        return 0.20
    return 0.05 if is_st else 0.10


def pull_full_market(basic: pd.DataFrame, sector: pd.DataFrame) -> None:
    dates = trade_dates(HISTORY_START, AS_OF)
    print(f"  full-market dates: {len(dates)} ({dates[0]} -> {dates[-1]})")
    meta = basic.set_index("ts_code")
    sector_map = sector.set_index("ts_code")["l1_name"].to_dict()
    limit_map = {code: _limit_ratio(row.market, row.name) for code, row in meta.iterrows()}

    snapshots = {date.replace("-", ""): {} for date in CONFIG["snapshot_dates"]}
    closes: dict[str, list[float]] = {}
    dates_seen: dict[str, list[str]] = {}
    breadth_rows, sector_rows = [], []

    for index, day in enumerate(dates, start=1):
        cache = RAW / f"daily_{day}.csv"
        if cache.exists():
            frame = pd.read_csv(cache, dtype={"ts_code": str, "trade_date": str})
        else:
            frame = api("daily", {"trade_date": day},
                        "ts_code,trade_date,close,pre_close,pct_chg,vol,amount")
            if not frame.empty:
                frame.to_csv(cache, index=False, encoding="utf-8-sig")
        if frame.empty:
            continue
        for column in ("close", "pre_close", "pct_chg", "amount", "vol"):
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        frame = frame.dropna(subset=["close", "pct_chg"])
        frame = frame.set_index("ts_code")
        frame["l1_name"] = pd.Series(sector_map).reindex(frame.index).fillna("未分类").values
        frame["market"] = meta["market"].reindex(frame.index).values
        frame["name"] = meta["name"].reindex(frame.index).values

        # --- rolling per-stock state -------------------------------------
        ma20 = pd.Series(np.nan, index=frame.index, dtype=float)
        ma60 = pd.Series(np.nan, index=frame.index, dtype=float)
        low120 = pd.Series(np.nan, index=frame.index, dtype=float)
        high120 = pd.Series(np.nan, index=frame.index, dtype=float)
        ret20 = pd.Series(np.nan, index=frame.index, dtype=float)
        ret60 = pd.Series(np.nan, index=frame.index, dtype=float)
        for code in frame.index:
            history = closes.setdefault(code, [])
            history.append(float(frame.at[code, "close"]))
            if len(history) >= 20:
                ma20[code] = float(np.mean(history[-20:]))
            if len(history) >= 60:
                ma60[code] = float(np.mean(history[-60:]))
            if len(history) >= 61:
                ret60[code] = history[-1] / history[-61] - 1
            if len(history) >= 21:
                ret20[code] = history[-1] / history[-21] - 1
            if len(history) >= 120:
                low120[code] = min(history[-120:])
                high120[code] = max(history[-120:])

        limits = pd.Series([limit_map.get(code, 0.10) for code in frame.index], index=frame.index)
        limit_up = (frame["pct_chg"] >= limits * 100 - 0.2).sum()
        limit_down = (frame["pct_chg"] <= -limits * 100 + 0.2).sum()

        breadth = {
            "trade_date": day,
            "n_stocks": int(len(frame)),
            "n_up": int((frame["pct_chg"] > 0).sum()),
            "n_down": int((frame["pct_chg"] < 0).sum()),
            "n_flat": int((frame["pct_chg"] == 0).sum()),
            "limit_up": int(limit_up),
            "limit_down": int(limit_down),
            "median_pct": float(frame["pct_chg"].median()),
            "mean_pct": float(frame["pct_chg"].mean()),
            "amount_billion": float(frame["amount"].sum() / 1e5),  # 千元 -> 亿元
            "pct_above_ma20": _share_above(frame, ma20),
            "pct_above_ma60": _share_above(frame, ma60),
            "pct_at_120d_low": _share_below(frame, low120),
            "pct_at_120d_high": _share_above(frame, high120),
            "median_ret20": float(ret20.median() * 100),
            "median_ret60": float(ret60.median() * 100),
            "pct_ret20_positive": float((ret20 > 0).sum() / ret20.notna().sum() * 100)
            if ret20.notna().any() else float("nan"),
        }
        breadth_rows.append(breadth)

        grouped = frame.groupby("l1_name")
        for l1, part in grouped:
            sector_rows.append({
                "trade_date": day,
                "l1_name": l1,
                "n": int(len(part)),
                "mean_pct": float(part["pct_chg"].mean()),
                "median_pct": float(part["pct_chg"].median()),
                "up_ratio": float((part["pct_chg"] > 0).mean() * 100),
                "amount_billion": float(part["amount"].sum() / 1e5),
            })

        if day in snapshots:
            snapshots[day] = frame.copy()

        if index % 25 == 0:
            print(f"    {day} ({index}/{len(dates)})")

    breadth = pd.DataFrame(breadth_rows).sort_values("trade_date")
    save(breadth, "breadth_daily.csv")
    save(pd.DataFrame(sector_rows).sort_values(["trade_date", "l1_name"]), "sector_daily.csv")

    # Snapshot joins with daily_basic (valuation / market cap).
    for day, frame in snapshots.items():
        if not len(frame):
            continue
        basic_cache = RAW / f"daily_basic_{day}.csv"
        if basic_cache.exists():
            basic_day = pd.read_csv(basic_cache, dtype={"ts_code": str})
        else:
            basic_day = api("daily_basic", {"trade_date": day},
                            "ts_code,turnover_rate,pe,pb,total_mv,circ_mv")
            if not basic_day.empty:
                basic_day.to_csv(basic_cache, index=False, encoding="utf-8-sig")
        for column in ("turnover_rate", "pe", "pb", "total_mv", "circ_mv"):
            basic_day[column] = pd.to_numeric(basic_day[column], errors="coerce")
        merged = frame.reset_index().merge(basic_day, on="ts_code", how="left")
        out = merged[["ts_code", "name", "market", "l1_name", "close", "pct_chg",
                      "turnover_rate", "pe", "pb", "total_mv", "circ_mv", "amount"]]
        save(out, f"snapshot_{day}.csv")


def pull_case_stocks() -> None:
    frames = []
    for code in CONFIG["case_universe"]:
        daily = api("daily", {"ts_code": code, "start_date": "20250101", "end_date": AS_OF.replace("-", "")},
                    "ts_code,trade_date,open,high,low,close,pre_close,pct_chg,vol,amount")
        adj = api("adj_factor", {"ts_code": code, "start_date": "20250101",
                                 "end_date": AS_OF.replace("-", "")},
                  "ts_code,trade_date,adj_factor")
        if daily.empty:
            continue
        merged = daily.merge(adj, on=["ts_code", "trade_date"], how="left")
        frames.append(merged)
    data = pd.concat(frames, ignore_index=True)
    data["close_adj"] = data["close"] * data["adj_factor"]
    save(data, "case_stocks_daily.csv")


def main() -> None:
    started = datetime.now(timezone.utc)
    print(f"Tushare acquisition start {started.isoformat()}  as_of={AS_OF}")
    print("[1/5] indices + valuation")
    pull_indices()
    print("[2/5] global / rates / fx")
    pull_global()
    print("[3/5] margin / northbound / ETF shares")
    pull_flow_data()
    print("[4/5] stock basics + SW industry membership")
    basic, sector = pull_stock_basic()
    print("[5/5] full-market breadth / sectors / snapshots + case stocks")
    pull_full_market(basic, sector)
    pull_case_stocks()

    metadata = {
        "source": "Tushare Pro (index_daily, index_dailybasic, daily, daily_basic, "
                  "index_global, fx_daily, us_tycr, shibor, margin, moneyflow_hsgt, "
                  "fund_share, stock_basic, index_member_all, adj_factor)",
        "as_of": AS_OF,
        "window_start": WINDOW_START,
        "history_start": HISTORY_START,
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "note": "Raw full-market dumps are not committed; only the reduced aggregates in data/seed.",
    }
    (SEED / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    print("done")


if __name__ == "__main__":
    main()
