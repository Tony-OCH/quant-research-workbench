"""Implementation checks required by Project 3 ("核验实现").

Each check is designed to fail loudly rather than to decorate the report:

1. hand calculation  - recompute three factor values from the raw snapshots,
                       independently of ``factor_panel``, and compare;
2. no look-ahead     - multiply every future price/turnover observation by a
                       large constant and confirm that no factor value on or
                       before the cut-off date changes;
3. label alignment   - recompute the 5-day forward label from adjusted closes;
4. coverage          - valid rows, days with >=5 assets, zero-variance and
                       insufficient-cross-section days for the main factors;
5. combo consistency - C must equal 0.5*A + 0.5*B on the common sample;
6. determinism       - two runs of the same code produce identical factors.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .research import FACTOR_CARDS, cross_section_z, factor_panel

MAIN_FACTORS = ["reversal5", "tol20", "tol60", "toa20", "toc5", "combo_ab"]
CHECK_POINTS = [("600519.SH", "2024-06-28"), ("000001.SZ", "2024-03-15")]


def _raw_prices(path: Path) -> pd.DataFrame:
    raw = pd.read_csv(path, dtype={"trade_date": str})
    raw["date"] = pd.to_datetime(raw["trade_date"], format="%Y%m%d")
    for column in ["open", "close", "vol", "adj_factor"]:
        raw[column] = pd.to_numeric(raw[column], errors="coerce")
    raw = raw.sort_values(["ts_code", "date"])
    reference = raw.groupby("ts_code")["adj_factor"].transform("last")
    raw["close_adj"] = raw["close"] * raw["adj_factor"] / reference
    raw["open_adj"] = raw["open"] * raw["adj_factor"] / reference
    return raw.rename(columns={"ts_code": "asset"})


def _raw_turnover(path: Path) -> pd.DataFrame:
    basic = pd.read_csv(path, dtype={"trade_date": str})
    basic["date"] = pd.to_datetime(basic["trade_date"], format="%Y%m%d")
    basic["asset"] = basic["ts_code"]
    for column in ["turnover_rate", "turnover_rate_f"]:
        basic[column] = pd.to_numeric(basic[column], errors="coerce")
    return basic.sort_values(["asset", "date"])


def hand_calculation(prices: pd.DataFrame, turnover: pd.DataFrame,
                     panel: pd.DataFrame, asset: str, date: str) -> dict:
    """Independent, step-by-step recomputation of reversal5 / tol20 / combo_ab."""
    day = pd.Timestamp(date)
    close = prices.pivot_table(index="date", columns="asset", values="close_adj")
    if asset not in close.columns or day not in close.index:
        return {"pass": False, "reason": f"{asset} {date} 不在样本中"}
    row = close.index.get_loc(day)
    if row < 20:
        return {"pass": False, "reason": "手算日之前不足 20 个交易日"}

    reversal = -(close.iloc[row] / close.iloc[row - 5] - 1.0)
    turnover_pivot = turnover.pivot_table(index="date", columns="asset", values="turnover_rate_f")
    alignment = turnover_pivot.reindex(close.index)[close.columns]
    to_mean = alignment.iloc[row - 19: row + 1].mean()
    tol = -to_mean
    z_rev = reversal.apply(lambda _: np.nan)
    z_rev = cross_section_z(reversal.dropna())
    tol_valid = tol.dropna()
    z_tol = cross_section_z(tol_valid)
    combo = 0.5 * z_rev.reindex(close.columns) + 0.5 * z_tol.reindex(close.columns)

    expected = {"reversal5": float(reversal[asset]),
                "tol20": float(tol[asset]),
                "combo_ab": float(combo[asset])}
    observed = panel[(panel["date"] == day) & (panel["asset"] == asset)]
    actual = {key: float(observed.iloc[0][key]) for key in expected}
    differences = {key: abs(expected[key] - actual[key]) for key in expected}
    passed = all(diff < 1e-10 for diff in differences.values())
    return {"asset": asset, "date": date, "expected": expected, "actual": actual,
            "abs_diff": differences, "pass": bool(passed)}


def lookahead_check(prices: pd.DataFrame, turnover: pd.DataFrame,
                    cutoff: str = "2024-06-28") -> dict:
    """Future prices and turnover must not change any factor on/before cutoff."""
    cutoff_day = pd.Timestamp(cutoff)

    def perturb(frame: pd.DataFrame, columns: list[str], factor: float) -> pd.DataFrame:
        altered = frame.copy()
        mask = altered["date"] > cutoff_day
        for column in columns:
            altered.loc[mask, column] = altered.loc[mask, column] * factor
        return altered

    shaken_prices = perturb(prices, ["close_adj", "open_adj", "close", "open"], 3.0)
    shaken_turnover = perturb(turnover, ["turnover_rate", "turnover_rate_f", "circ_mv"], 5.0)
    base = factor_panel(prices, turnover)
    shaken = factor_panel(shaken_prices, shaken_turnover)

    columns = [column for column in FACTOR_CARDS if column in base.columns]
    before = base[base["date"] <= cutoff_day]
    after = shaken[shaken["date"] <= cutoff_day]
    comparison = before[["date", "asset", *columns]].merge(
        after[["date", "asset", *columns]], on=["date", "asset"], suffixes=("_base", "_shaken"))
    differences = {}
    for column in columns:
        diff = (comparison[f"{column}_base"] - comparison[f"{column}_shaken"]).abs()
        differences[column] = float(diff.max()) if diff.notna().any() else 0.0
    passed = all(value < 1e-10 for value in differences.values())
    return {"cutoff": cutoff, "max_abs_diff_by_factor": differences,
            "rows_compared": int(len(comparison)), "pass": bool(passed)}


def label_check(panel: pd.DataFrame) -> dict:
    expected = (panel.sort_values(["asset", "date"]).groupby("asset")["close_adj"]
                .shift(-5) / panel.sort_values(["asset", "date"])["close_adj"] - 1)
    from .compare import add_labels
    actual = add_labels(panel)["fwd5"]
    diff = float((expected - actual).abs().max())
    return {"max_abs_diff": diff, "pass": bool(diff < 1e-12)}


def coverage_check(panel: pd.DataFrame) -> dict:
    rows = []
    for factor in MAIN_FACTORS:
        valid = panel[factor].notna()
        per_day = valid.groupby(panel["date"]).sum()
        daily_std = panel.groupby("date")[factor].std(ddof=0)
        enough = per_day[per_day >= 5].index
        zero_variance = int((daily_std.loc[enough].fillna(0) <= 1e-15).sum())
        insufficient = int(((per_day > 0) & (per_day < 5)).sum())
        rows.append({
            "factor": factor,
            "valid_rows": int(valid.sum()),
            "coverage": float(valid.mean()),
            "days_with_5plus": int((per_day >= 5).sum()),
            "trading_days": int(panel["date"].nunique()),
            "insufficient_cross_section_days": insufficient,
            "zero_variance_days": zero_variance,
            "first_valid": str(panel.loc[valid, "date"].min().date()) if valid.any() else "",
        })
    return {"factors": rows,
            "pass": all(row["valid_rows"] > 0 and row["days_with_5plus"] > 100 for row in rows)}


def combo_check(panel: pd.DataFrame, common: pd.DataFrame) -> dict:
    from .compare import PRIMARY_A, PRIMARY_B, PRIMARY_C
    from .research import preprocess
    a = preprocess(panel, PRIMARY_A)[["date", "asset", "value"]].rename(columns={"value": "A"})
    b = preprocess(panel, PRIMARY_B)[["date", "asset", "value"]].rename(columns={"value": "B"})
    c = preprocess(panel, PRIMARY_C, pre_normalized=True)[["date", "asset", "value"]].rename(columns={"value": "C"})
    merged = a.merge(b, on=["date", "asset"]).merge(c, on=["date", "asset"])
    merged["combo"] = 0.5 * merged["A"] + 0.5 * merged["B"]
    diff = float((merged["combo"] - merged["C"]).abs().max())
    common_diff = float((common["zC"] - (0.5 * common["zA"] + 0.5 * common["zB"])).abs().max())
    return {"max_abs_diff": diff, "common_sample_max_abs_diff": common_diff,
            "pass": bool(max(diff, common_diff) < 1e-12)}


def determinism_check(prices: pd.DataFrame, turnover: pd.DataFrame) -> dict:
    first = factor_panel(prices, turnover)
    second = factor_panel(prices, turnover)
    columns = [column for column in FACTOR_CARDS if column in first.columns]
    diff = float((first[columns] - second[columns]).abs().max().max())
    return {"max_abs_diff": diff, "pass": bool(diff < 1e-15)}


def data_check(panel: pd.DataFrame, turnover_quality: dict,
               price_quality: dict, turnover_metadata: dict) -> dict:
    duplicate_keys = int(panel.duplicated(["date", "asset"]).sum())
    null_turnover = int(panel["turnover_rate_f"].isna().sum())
    nonpositive = int((panel["turnover_rate_f"] <= 0).sum())
    passed = (duplicate_keys == 0 and null_turnover == 0 and nonpositive == 0
              and turnover_quality["coverage"] >= 0.99)
    return {"duplicate_keys": duplicate_keys, "null_turnover_rate_f": null_turnover,
            "nonpositive_turnover_rate_f": nonpositive,
            "price_rows": price_quality["clean_rows"],
            "turnover_rows": turnover_metadata.get("rows", len(panel)),
            "turnover_coverage": turnover_quality["coverage"],
            "assets": int(panel["asset"].nunique()),
            "dates": int(panel["date"].nunique()),
            "start": str(panel["date"].min().date()),
            "end": str(panel["date"].max().date()),
            "pass": bool(passed)}


def run_checks(prices: pd.DataFrame, turnover: pd.DataFrame, panel: pd.DataFrame,
               common: pd.DataFrame, turnover_quality: dict, price_quality: dict,
               turnover_metadata: dict) -> dict:
    results = {
        "data": data_check(panel, turnover_quality, price_quality, turnover_metadata),
        "hand_calculation": [hand_calculation(prices, turnover, panel, asset, date)
                             for asset, date in CHECK_POINTS],
        "lookahead": lookahead_check(prices, turnover),
        "label": label_check(panel),
        "coverage": coverage_check(panel),
        "combo": combo_check(panel, common),
        "determinism": determinism_check(prices, turnover),
        "common_sample": {"rows": int(len(common)),
                          "dates": int(common["date"].nunique()),
                          "start": str(common["date"].min().date()),
                          "end": str(common["date"].max().date())},
    }
    results["passed"] = bool(
        results["data"]["pass"]
        and all(item["pass"] for item in results["hand_calculation"])
        and results["lookahead"]["pass"]
        and results["label"]["pass"]
        and results["coverage"]["pass"]
        and results["combo"]["pass"]
        and results["determinism"]["pass"])
    return results
