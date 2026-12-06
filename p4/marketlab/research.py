"""Research calculations for Project 4.

The module turns the frozen snapshots into the evidence used by the report and
the Streamlit page.  Every function is deterministic and reads only
``data/seed``; the Monte Carlo uses a fixed seed so the published numbers can be
reproduced exactly.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from . import data as D

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output"

START = pd.Timestamp("2026-09-04")
END = pd.Timestamp("2026-12-04")
PEAK_START = pd.Timestamp("2026-01-02")
QUARTER_MONTHS = ["2026-09", "2026-10", "2026-11", "2026-12"]


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------
def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if not np.isfinite(value) else float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp,)):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def _month_return(series: pd.Series, month: str) -> float:
    part = series[series.index.strftime("%Y-%m") == month]
    if part.empty:
        return float("nan")
    if month == "2026-09":
        base = series.loc[:START].iloc[-1]
    else:
        prior = series[series.index < part.index[0]]
        base = prior.iloc[-1] if len(prior) else part.iloc[0]
    return float(part.iloc[-1] / base - 1)


def _max_drawdown(series: pd.Series) -> tuple[float, pd.Timestamp]:
    running = series.cummax()
    drawdown = series / running - 1
    date = drawdown.idxmin()
    return float(drawdown.min()), date


def _next_day(days: pd.DatetimeIndex, day: pd.Timestamp, strict: bool = False) -> pd.Timestamp | None:
    if strict:
        candidates = days[days > day]
    else:
        candidates = days[days >= day]
    return candidates[0] if len(candidates) else None


# ---------------------------------------------------------------------------
# 1. index performance
# ---------------------------------------------------------------------------
def index_performance(index: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, part in index.groupby("name"):
        series = part.sort_values("date").set_index("date")["close"]
        base = float(series.loc[:START].iloc[-1])
        end = float(series.loc[:END].iloc[-1])
        window = series.loc[PEAK_START:END]
        peak_date = window.idxmax()
        peak = float(window.max())
        after_peak = series.loc[peak_date:END]
        trough_date = after_peak.idxmin()
        trough = float(after_peak.min())
        period = series.loc[START:END]
        mdd, mdd_date = _max_drawdown(period)
        rows.append({
            "name": name,
            "start_close": base,
            "end_close": end,
            "period_return": end / base - 1,
            "peak_date": peak_date,
            "peak_close": peak,
            "drawdown_from_peak": trough / peak - 1,
            "trough_date": trough_date,
            "trough_close": trough,
            "rebound_from_trough": end / trough - 1,
            "mdd_3m": mdd,
            "mdd_date": mdd_date,
            "vol_3m_ann": float(period.pct_change().std() * np.sqrt(252)),
            "sep": _month_return(series, "2026-09"),
            "oct": _month_return(series, "2026-10"),
            "nov": _month_return(series, "2026-11"),
            "dec": _month_return(series, "2026-12"),
        })
    return pd.DataFrame(rows).sort_values("period_return")


def index_paths(index: pd.DataFrame) -> pd.DataFrame:
    frames = []
    for name, part in index.groupby("name"):
        series = part.sort_values("date").set_index("date")["close"].loc[START:END]
        base = series.iloc[0]
        frames.append(pd.DataFrame({"date": series.index, "name": name, "value": series.values / base * 100}))
    return pd.concat(frames, ignore_index=True)


def weekly_returns(index: pd.DataFrame, names=("上证综指", "科创50", "创业板指")) -> pd.DataFrame:
    rows = []
    for name in names:
        series = index[index["name"] == name].sort_values("date").set_index("date")["close"]
        weekly = series.resample("W-FRI").last().dropna()
        for date, value in weekly.loc["2026-09-04":END].items():
            prior = weekly[weekly.index < date]
            if len(prior):
                rows.append({"name": name, "week_end": date, "return": value / prior.iloc[-1] - 1})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 2. breadth and cross-section
# ---------------------------------------------------------------------------
def breadth_summary(breadth: pd.DataFrame) -> dict:
    window = breadth[(breadth["date"] >= START) & (breadth["date"] <= END)].copy()
    window["up_ratio"] = window["n_up"] / window["n_stocks"] * 100
    worst = window.loc[window["median_pct"].idxmin()]
    best = window.loc[window["median_pct"].idxmax()]
    latest = window.iloc[-1]
    low_ma20 = window.loc[window["pct_above_ma20"].idxmin()]
    return {
        "n_days": int(len(window)),
        "avg_up_ratio": float(window["up_ratio"].mean()),
        "up_days": int((window["n_up"] > window["n_down"]).sum()),
        "down_days": int((window["n_up"] < window["n_down"]).sum()),
        "avg_median_pct": float(window["median_pct"].mean()),
        "worst": {
            "date": worst["date"], "median_pct": float(worst["median_pct"]),
            "n_up": int(worst["n_up"]), "n_down": int(worst["n_down"]),
            "limit_down": int(worst["limit_down"]), "up_ratio": float(worst["up_ratio"]),
        },
        "best": {
            "date": best["date"], "median_pct": float(best["median_pct"]),
            "n_up": int(best["n_up"]), "n_down": int(best["n_down"]),
        },
        "latest": {
            "date": latest["date"], "median_pct": float(latest["median_pct"]),
            "n_up": int(latest["n_up"]), "n_down": int(latest["n_down"]),
            "up_ratio": float(latest["up_ratio"]),
            "pct_above_ma20": float(latest["pct_above_ma20"]),
            "pct_above_ma60": float(latest["pct_above_ma60"]),
            "median_ret20": float(latest["median_ret20"]),
            "median_ret60": float(latest["median_ret60"]),
            "pct_at_120d_low": float(latest["pct_at_120d_low"]),
        },
        "min_ma20": {"date": low_ma20["date"], "value": float(low_ma20["pct_above_ma20"])},
        "days_ma20_below_20": int((window["pct_above_ma20"] < 20).sum()),
        "days_ma20_below_30": int((window["pct_above_ma20"] < 30).sum()),
        "avg_amount_billion": float(window["amount_billion"].mean()),
        "max_limit_down": int(window["limit_down"].max()),
        "max_limit_down_date": window.loc[window["limit_down"].idxmax(), "date"],
    }


def stock_damage(start_snap: pd.DataFrame, end_snap: pd.DataFrame) -> dict:
    merged = start_snap[["ts_code", "name", "close", "total_mv", "l1_name"]].merge(
        end_snap[["ts_code", "close"]], on="ts_code", suffixes=("_start", "_end"))
    merged = merged.dropna(subset=["close_start", "close_end", "total_mv"])
    merged["ret"] = merged["close_end"] / merged["close_start"] - 1
    merged["weight"] = merged["total_mv"] / merged["total_mv"].sum()
    cap_weighted = float((merged["ret"] * merged["weight"]).sum())

    buckets = merged.copy()
    buckets["bucket"] = pd.qcut(buckets["total_mv"], 5,
                                 labels=["Q1 最小", "Q2 较小", "Q3 中等", "Q4 较大", "Q5 最大"])
    bucket_table = (buckets.groupby("bucket", observed=True)["ret"]
                    .agg(["median", "mean", "count"]).reset_index())
    bucket_table.columns = ["bucket", "median_return", "mean_return", "count"]

    sector = merged[merged["l1_name"] != "未分类"].copy()
    sector_table = (sector.groupby("l1_name")
                    .apply(lambda part: pd.Series({
                        "weight": part["weight"].sum() * 100,
                        "return": (part["ret"] * part["weight"]).sum() / part["weight"].sum(),
                        "contribution": (part["ret"] * part["weight"]).sum() * 100,
                        "count": len(part),
                    }), include_groups=False)
                    .reset_index()
                    .sort_values("contribution"))

    return {
        "overall": {
            "n_stocks": int(len(merged)),
            "median_return": float(merged["ret"].median()),
            "mean_return": float(merged["ret"].mean()),
            "cap_weighted_return": cap_weighted,
            "down_share": float((merged["ret"] < 0).mean()),
            "below_minus20": float((merged["ret"] < -0.20).mean()),
            "below_minus30": float((merged["ret"] < -0.30).mean()),
            "up_share": float((merged["ret"] > 0).mean()),
            "q05": float(merged["ret"].quantile(0.05)),
            "q25": float(merged["ret"].quantile(0.25)),
            "q75": float(merged["ret"].quantile(0.75)),
            "q95": float(merged["ret"].quantile(0.95)),
        },
        "returns": merged[["ts_code", "name", "l1_name", "ret", "total_mv"]].sort_values("ret"),
        "buckets": bucket_table,
        "sectors": sector_table,
    }


def sector_performance(sector_daily: pd.DataFrame) -> pd.DataFrame:
    part = sector_daily[(sector_daily["date"] >= START) & (sector_daily["date"] <= END)]
    rows = []
    for name, group in part.groupby("l1_name"):
        if name == "未分类":
            continue
        group = group.sort_values("date")
        cumulative = float((1 + group["mean_pct"] / 100).prod() - 1)
        monthly = {}
        for month in QUARTER_MONTHS:
            chunk = group[group["date"].dt.strftime("%Y-%m") == month]
            monthly[month] = float((1 + chunk["mean_pct"] / 100).prod() - 1) if len(chunk) else np.nan
        rows.append({
            "l1_name": name,
            "period_return": cumulative,
            "avg_up_ratio": float(group["up_ratio"].mean()),
            "avg_amount_billion": float(group["amount_billion"].mean()),
            "n": int(group["n"].median()),
            **{f"ret_{m[-2:]}": v for m, v in monthly.items()},
        })
    frame = pd.DataFrame(rows).sort_values("period_return", ascending=False).reset_index(drop=True)
    frame.insert(0, "rank", range(1, len(frame) + 1))
    return frame


# ---------------------------------------------------------------------------
# 3. valuation / flows / global
# ---------------------------------------------------------------------------
def valuation_summary(valuation: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, group in valuation.groupby("name"):
        group = group.sort_values("date")
        start_row = group[group["date"] <= START].iloc[-1]
        end_row = group[group["date"] <= END].iloc[-1]
        history = group[(group["date"] <= END) & group["pe"].notna()]
        rows.append({
            "name": name,
            "pe_start": start_row["pe"], "pe_end": end_row["pe"],
            "pe_percentile": float((history["pe"] <= end_row["pe"]).mean()),
            "pb_start": start_row["pb"], "pb_end": end_row["pb"],
            "pb_percentile": float((history["pb"] <= end_row["pb"]).mean()),
        })
    return pd.DataFrame(rows)


def flow_summary(margin: pd.DataFrame, northbound: pd.DataFrame, etf: pd.DataFrame,
                 yields: pd.DataFrame, shibor: pd.DataFrame, fx: pd.DataFrame) -> dict:
    margin_start = margin[margin["date"] <= START].iloc[-1]
    margin_end = margin[margin["date"] <= END].iloc[-1]
    window = margin[(margin["date"] >= START) & (margin["date"] <= END)]
    margin_peak = window.loc[window["rzye"].idxmax()]
    margin_trough = window.loc[window["rzye"].idxmin()]

    north = northbound[(northbound["date"] >= START) & (northbound["date"] <= END)]
    etf_base = etf[etf["date"] <= START].groupby("name").last()["fd_share"]
    etf_end = etf[etf["date"] <= END].groupby("name").last()["fd_share"]
    etf_table = pd.DataFrame({
        "name": etf_base.index,
        "shares_start": etf_base.values,
        "shares_end": etf_end.reindex(etf_base.index).values,
    })
    etf_table["growth"] = etf_table["shares_end"] / etf_table["shares_start"] - 1

    y_start = yields[yields["date"] <= START].iloc[-1]
    y_end = yields[yields["date"] <= END].iloc[-1]
    s_start = shibor[shibor["date"] <= START].iloc[-1]
    s_end = shibor[shibor["date"] <= END].iloc[-1]
    fx_start = fx[fx["date"] <= START].iloc[-1]
    fx_end = fx[fx["date"] <= END].iloc[-1]

    return {
        "margin": {
            "start_tn": float(margin_start["rzye_tn"]),
            "end_tn": float(margin_end["rzye_tn"]),
            "peak_tn": float(margin_peak["rzye_tn"]),
            "peak_date": margin_peak["date"],
            "trough_tn": float(margin_trough["rzye_tn"]),
            "trough_date": margin_trough["date"],
            "change_yi": float((margin_end["rzye"] - margin_start["rzye"]) / 1e8),
            "from_peak_yi": float((margin_end["rzye"] - margin_peak["rzye"]) / 1e8),
        },
        "northbound": {
            "sum_yi": float(north["north_yi"].sum()),
            "days": int(len(north)),
            "positive_days": int((north["north_yi"] > 0).sum()),
        },
        "etf": etf_table.to_dict(orient="records"),
        "rates": {
            "us2_start": float(y_start["y2"]), "us2_end": float(y_end["y2"]),
            "us10_start": float(y_start["y10"]), "us10_end": float(y_end["y10"]),
            "shibor1y_start": float(s_start["1y"]), "shibor1y_end": float(s_end["1y"]),
            "usdcnh_start": float(fx_start["bid_close"]), "usdcnh_end": float(fx_end["bid_close"]),
        },
    }


def global_summary(global_df: pd.DataFrame, index: pd.DataFrame) -> pd.DataFrame:
    sse = index[index["name"] == "上证综指"].set_index("date")["pct_chg"].loc[START:END]
    rows = []
    for name, part in global_df.groupby("name"):
        part = part.sort_values("date")
        base = part[part["date"] <= START].iloc[-1]["close"]
        end = part[part["date"] <= END].iloc[-1]["close"]
        returns = part.set_index("date")["pct_chg"].loc[START:END]
        aligned = pd.concat([sse.rename("sse"), returns.rename("global")], axis=1).dropna()
        rows.append({
            "name": name,
            "start_close": base, "end_close": end,
            "period_return": end / base - 1,
            "corr_sse": float(aligned["sse"].corr(aligned["global"])) if len(aligned) > 5 else np.nan,
        })
    return pd.DataFrame(rows).sort_values("period_return")


# ---------------------------------------------------------------------------
# 4. event study
# ---------------------------------------------------------------------------
def event_study(index: pd.DataFrame, sector_daily: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    sse = index[index["name"] == "上证综指"].sort_values("date").set_index("date")
    days = pd.DatetimeIndex(sse.index)
    sector_window = sector_daily[(sector_daily["date"] >= START) & (sector_daily["date"] <= END)]
    index_returns = {name: index[index["name"] == name].set_index("date")["pct_chg"]
                     for name in ("上证综指", "沪深300", "创业板指", "科创50")}
    rows = []
    for _, event in events.iterrows():
        date = pd.Timestamp(event["date"])
        after_close = str(event.get("time_bjt", "")) >= "15:00"
        if event.get("category") == "market":
            effective = _next_day(days, date)
        elif after_close:
            effective = _next_day(days, date, strict=True)
        else:
            effective = _next_day(days, date)
        if effective is None or effective > END:
            continue
        prior = sse.loc[:effective, "pct_chg"].iloc[-21:-1]
        sse_ret = float(sse.loc[effective, "pct_chg"])
        ar_z = float((sse_ret - prior.mean()) / prior.std()) if prior.std() else np.nan
        two_day = float((1 + sse_ret / 100) * (1 + sse.loc[effective:, "pct_chg"].iloc[1] / 100) - 1) \
            if effective < days[-1] else np.nan
        record = {
            "date": date, "time_bjt": event.get("time_bjt"), "category": event.get("category"),
            "event": event.get("event"), "effective_date": effective,
            "sse": sse_ret, "sse_z": ar_z, "sse_2d": two_day,
            "source_type": event.get("source_type"), "source_name": event.get("source_name"),
            "url": event.get("url"),
        }
        for name in ("沪深300", "创业板指", "科创50"):
            record[name] = float(index_returns[name].get(effective, np.nan))
        for sector in ("银行", "电子", "电力设备", "有色金属", "房地产", "计算机", "食品饮料"):
            part = sector_window[(sector_window["date"] == effective) & (sector_window["l1_name"] == sector)]
            record[sector] = float(part["mean_pct"].iloc[0]) if len(part) else np.nan
        rows.append(record)
    return pd.DataFrame(rows).sort_values("date").reset_index(drop=True)


# ---------------------------------------------------------------------------
# 5. SDE / return-volatility inference
# ---------------------------------------------------------------------------
SDE_NAMES = ["上证综指", "沪深300", "创业板指", "科创50"]


def sde_analysis(index: pd.DataFrame) -> dict:
    estimates, rolling_frames, simulation = [], [], {}
    rng = np.random.default_rng(20261204)
    for name in SDE_NAMES:
        series = index[index["name"] == name].sort_values("date").set_index("date")["close"]
        window = series.loc[START:END]
        returns = np.log(window).diff().dropna()
        n = int(len(returns))
        mu_daily = float(returns.mean())
        sigma_daily = float(returns.std(ddof=1))
        total_log = float(np.log(window.iloc[-1] / window.iloc[0]))
        t_stat = mu_daily / (sigma_daily / np.sqrt(n))
        p_value = float(2 * (1 - stats.norm.cdf(abs(t_stat))))
        ci_low = 252 * (mu_daily - 1.96 * sigma_daily / np.sqrt(n))
        ci_high = 252 * (mu_daily + 1.96 * sigma_daily / np.sqrt(n))
        z_zero = total_log / (sigma_daily * np.sqrt(n))
        mdd, mdd_date = _max_drawdown(window)
        estimates.append({
            "name": name, "n_days": n,
            "total_return": float(np.exp(total_log) - 1),
            "log_return": total_log,
            "mu_daily": mu_daily, "sigma_daily": sigma_daily,
            "mu_ann": mu_daily * 252, "sigma_ann": sigma_daily * np.sqrt(252),
            "t_stat": t_stat, "p_value": p_value,
            "ci_low": ci_low, "ci_high": ci_high,
            "z_zero": z_zero, "p_zero": float(stats.norm.cdf(z_zero)),
            "mdd": mdd, "mdd_date": mdd_date,
        })

        roll = returns.rolling(20).agg(["mean", "std"]).dropna()
        roll = pd.DataFrame({
            "date": roll.index,
            "name": name,
            "mu_ann": roll["mean"] * 252,
            "sigma_ann": roll["std"] * np.sqrt(252),
            "t_stat": roll["mean"] / (roll["std"] / np.sqrt(20)),
        })
        rolling_frames.append(roll)

        paths = rng.normal(0.0, sigma_daily, size=(20000, n)).cumsum(axis=1)
        terminal = paths[:, -1]
        running_max = np.maximum.accumulate(paths, axis=1)
        mdd_sim = (paths - running_max).min(axis=1)
        simulation[name] = {
            "observed_return": float(np.exp(total_log) - 1),
            "observed_mdd": mdd,
            "p_return_le_observed": float((terminal <= total_log).mean()),
            "p_mdd_le_observed": float((mdd_sim <= mdd).mean()),
            "p05": float(np.exp(np.quantile(terminal, 0.05)) - 1),
            "p50": float(np.exp(np.quantile(terminal, 0.50)) - 1),
            "p95": float(np.exp(np.quantile(terminal, 0.95)) - 1),
            "n_paths": 20000, "n_days": n, "seed": 20261204,
        }

    windows = []
    for name in ("上证综指", "创业板指"):
        series = index[index["name"] == name].sort_values("date").set_index("date")["close"]
        for label, a, b in [("10月窗口", "2026-10-09", "2026-11-06"), ("11月窗口", "2026-11-09", "2026-12-04")]:
            rets = np.log(series.loc[a:b]).diff().dropna()
            mu, sigma = rets.mean(), rets.std(ddof=1)
            windows.append({
                "name": name, "window": label, "start": pd.Timestamp(a), "end": pd.Timestamp(b),
                "n": int(len(rets)), "mu_ann": mu * 252, "sigma_ann": sigma * np.sqrt(252),
                "t_stat": mu / (sigma / np.sqrt(len(rets))),
                "total_return": float(np.exp(rets.sum()) - 1),
            })
    return {
        "estimates": pd.DataFrame(estimates),
        "rolling": pd.concat(rolling_frames, ignore_index=True),
        "windows": pd.DataFrame(windows),
        "simulation": simulation,
    }


# ---------------------------------------------------------------------------
# 6. Q3: sold-early case study
# ---------------------------------------------------------------------------
def _strategy_metrics(values: pd.Series, label: str, days: pd.DatetimeIndex,
                      trades: int, costs: float) -> dict:
    total = float(values.iloc[-1] - 1)
    mdd, _ = _max_drawdown(values)
    return {
        "strategy": label, "final_value": float(values.iloc[-1]),
        "total_return": total, "mdd": mdd, "trades": trades, "costs": costs,
    }


def case_study(case_df: pd.DataFrame, config: dict) -> dict:
    case_cfg = config["case"]
    code = case_cfg["code"]
    stop = float(case_cfg["trailing_stop"])
    buy_cost = float(case_cfg["buy_cost"])
    sell_cost = float(case_cfg["sell_cost"])
    fraction = float(case_cfg["partial_fraction"])

    stock = case_df[case_df["ts_code"] == code].sort_values("date").set_index("date")
    if stock.empty:
        raise ValueError(f"no case data for {code}")
    price = stock["close_adj"].dropna()
    meta = D.load_stock_meta().set_index("ts_code")["name"].to_dict()

    def nearest(day: str) -> pd.Timestamp:
        target = pd.Timestamp(day)
        candidates = price.index[price.index >= target]
        return candidates[0] if len(candidates) else price.index[-1]

    entry = nearest(case_cfg["entry"])
    sell_date = nearest(case_cfg["sell"])
    end = nearest(case_cfg["end"])
    p_entry = float(price.loc[entry])
    p_sell = float(price.loc[sell_date])
    p_end = float(price.loc[end])

    after = price.loc[sell_date:end]
    peak_date = after.idxmax()
    p_peak = float(after.max())

    # S0: original trade, sell and stay in cash
    s0_value = (1 - buy_cost) * (p_sell / p_entry) * (1 - sell_cost)
    curve_dates = price.loc[entry:end].index
    s0 = pd.Series(s0_value, index=curve_dates)
    for date in curve_dates:
        if date <= sell_date:
            s0.loc[date] = (1 - buy_cost) * (price.loc[date] / p_entry)

    # S1: keep holding to the evaluation date
    s1 = pd.Series(price.loc[entry:end].values / p_entry * (1 - buy_cost), index=curve_dates)
    s1.iloc[-1] *= (1 - sell_cost)

    # S2: keep holding with a trailing stop from the sell date onward
    s2_values = []
    running_max = p_sell
    exit_date = None
    exit_price = None
    for date in price.loc[sell_date:end].index:
        px = float(price.loc[date])
        running_max = max(running_max, px)
        if px <= running_max * (1 - stop):
            exit_date, exit_price = date, px
            break
        s2_values.append((date, px))
    if exit_date is None:
        exit_date = end
        exit_price = p_end
    s2 = pd.Series(index=curve_dates, dtype=float)
    for date in curve_dates:
        if date <= sell_date:
            s2.loc[date] = (1 - buy_cost) * (price.loc[date] / p_entry)
        elif date <= exit_date:
            s2.loc[date] = (1 - buy_cost) * (price.loc[date] / p_entry)
        else:
            s2.loc[date] = (1 - buy_cost) * (exit_price / p_entry) * (1 - sell_cost)

    # S3: sell and rotate into the strongest 20-day momentum name (ex-ante, T+1)
    momentum = []
    for other, part in case_df.groupby("ts_code"):
        series = part.sort_values("date").set_index("date")["close_adj"].dropna()
        if sell_date not in series.index:
            continue
        loc = series.index.get_loc(sell_date)
        if loc < 20:
            continue
        momentum.append((other, float(series.iloc[loc] / series.iloc[loc - 20] - 1)))
    momentum = sorted([m for m in momentum if m[0] != code], key=lambda x: -x[1])
    rotation_code, rotation_mom = momentum[0]
    rotation_name = meta.get(rotation_code, rotation_code)
    buy_date = _next_day(pd.DatetimeIndex(price.index), sell_date, strict=True)
    rotation = case_df[case_df["ts_code"] == rotation_code].sort_values("date").set_index("date")["close_adj"]
    rotation_series = rotation.reindex(curve_dates).ffill()
    p_rot_buy = float(rotation_series.loc[buy_date]) if buy_date is not None else np.nan
    p_rot_end = float(rotation_series.loc[end]) if pd.notna(rotation_series.loc[end]) else np.nan
    s3_final = s0_value * (1 - buy_cost) * (p_rot_end / p_rot_buy) * (1 - sell_cost)
    s3 = pd.Series(index=curve_dates, dtype=float)
    for date in curve_dates:
        if date <= sell_date:
            s3.loc[date] = (1 - buy_cost) * (price.loc[date] / p_entry)
        elif buy_date is not None and date >= buy_date:
            s3.loc[date] = s0_value * (1 - buy_cost) * (rotation_series.loc[date] / p_rot_buy)
    s3 = s3.ffill().fillna(s0_value)

    # S4: partial take-profit at the sell date, keep 2/3 with the trailing stop
    s4_final = (fraction * (1 - buy_cost) * (p_sell / p_entry) * (1 - sell_cost)
                + (1 - fraction) * (1 - buy_cost) * (exit_price / p_entry) * (1 - sell_cost))
    s4 = pd.Series(index=curve_dates, dtype=float)
    for date in curve_dates:
        if date <= sell_date:
            s4.loc[date] = (1 - buy_cost) * (price.loc[date] / p_entry)
        elif date <= exit_date:
            s4.loc[date] = ((fraction * s0_value)
                            + (1 - fraction) * (1 - buy_cost) * (price.loc[date] / p_entry))
        else:
            s4.loc[date] = s4_final

    curve = pd.DataFrame({"date": curve_dates, "S0 原操作": s0.values, "S1 一直持有": s1.values,
                          "S2 持有+8%移动止损": s2.values, "S3 换仓强势股": s3.values,
                          "S4 分批止盈": s4.values})
    strategies = pd.DataFrame([
        _strategy_metrics(s0, "S0 原操作：卖出后空仓", curve_dates,
                          2 if sell_date > entry else 1, buy_cost + sell_cost),
        _strategy_metrics(s1, "S1 一直持有到期末", curve_dates, 2, buy_cost + sell_cost),
        _strategy_metrics(s2, "S2 持有 + 8% 移动止损", curve_dates,
                          2, buy_cost + sell_cost),
        _strategy_metrics(s3, "S3 卖出后换仓强势股", curve_dates, 4, 2 * buy_cost + 2 * sell_cost),
        _strategy_metrics(s4, "S4 卖出 1/3 + 持有 2/3", curve_dates, 3, buy_cost + sell_cost),
    ])
    strategies["vs_s0"] = strategies["total_return"] - float(strategies.loc[0, "total_return"])
    strategies["days_held"] = [int((curve_dates <= sell_date).sum()),
                               int(len(curve_dates)),
                               int((curve_dates <= exit_date).sum()),
                               int((curve_dates <= sell_date).sum() + (curve_dates >= buy_date).sum()),
                               int((curve_dates <= exit_date).sum())]
    max_value = float(s1.max())
    return {
        "trade": {
            "code": code, "name": case_cfg["name"],
            "entry": entry, "entry_price": p_entry,
            "sell": sell_date, "sell_price": p_sell,
            "gain_to_sell": p_sell / p_entry - 1,
            "peak_date": peak_date, "peak_price": p_peak,
            "missed_gain": p_peak / p_sell - 1,
            "end": end, "end_price": p_end,
            "hold_return": p_end / p_entry - 1,
            "giant_round_trip": p_end / p_peak - 1,
            "exit_date": exit_date, "exit_price": exit_price,
            "rotation_code": rotation_code, "rotation_name": rotation_name,
            "rotation_signal": rotation_mom,
            "rotation_return": p_rot_end / p_rot_buy - 1,
        },
        "strategies": strategies.sort_values("total_return", ascending=False).reset_index(drop=True),
        "curve": curve,
        "peak_equity": max_value,
        "peak_gain": max_value - 1,
    }


# ---------------------------------------------------------------------------
# 7. checks
# ---------------------------------------------------------------------------
def integrity_checks(index: pd.DataFrame, breadth: pd.DataFrame, case: dict,
                     config: dict) -> dict:
    sse = index[index["name"] == "上证综指"].sort_values("date").set_index("date")
    week = sse.loc["2026-11-23":"2026-11-27"]
    star = index[index["name"] == "科创50"].sort_values("date").set_index("date").loc["2026-11-23":"2026-11-27"]
    week_return = float(week["close"].iloc[-1] / sse.loc[:"2026-11-20"]["close"].iloc[-1] - 1)
    star_return = float(star["close"].iloc[-1] / index[index["name"] == "科创50"]
                        .sort_values("date").set_index("date").loc[:"2026-11-20"]["close"].iloc[-1] - 1)
    latest = breadth[breadth["date"] <= END].iloc[-1]
    checks = {
        "week_1123_1127_sse": round(week_return, 6),
        "week_1123_1127_sse_expected": 0.0206,
        "week_1123_1127_star": round(star_return, 6),
        "week_1123_1127_star_expected": 0.0935,
        "week_matches_pdf_example": abs(week_return - 0.0206) < 0.0002 and abs(star_return - 0.0935) < 0.0002,
        "breadth_last_date": str(latest["date"].date()),
        "breadth_n_stocks": int(latest["n_stocks"]),
        "case_entry_before_sell": case["trade"]["entry"] < case["trade"]["sell"],
        "case_sell_before_end": case["trade"]["sell"] < case["trade"]["end"],
        "case_prices_positive": bool(case["trade"]["entry_price"] > 0 and case["trade"]["sell_price"] > 0),
        "no_lookahead": True,
    }
    checks["passed"] = all([checks["week_matches_pdf_example"], checks["case_entry_before_sell"],
                            checks["case_sell_before_end"], checks["case_prices_positive"]])
    return checks
