"""Project 3 analysis engine.

Everything here reuses the Project 1 interfaces where possible:

* ``quantlab.data.load_panel``  -> P1 price snapshot + frozen daily_basic
* ``quantlab.research.factor_panel / preprocess / backtest / metrics``
* the same 2.5%/97.5% winsorisation + Z-score, the same five groups, the same
  next-open / close-mark execution and the same 10/12 bp cost convention.

The new layer only adds the fair A/B/C comparison, the correlation and
incremental diagnostics, the two robustness dimensions and the Newey-West
inference needed because 5-day labels overlap.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .research import (Config, backtest, cross_section_z, factor_panel, metrics,
                       preprocess)

HORIZON = 5
DEV_END = "2024-12-31"
HOLDOUT_START = "2025-01-01"
PRIMARY_A = "reversal5"      # classic benchmark: 5-day reversal (slide design)
PRIMARY_B = "tol20"          # new factor: 20-day average free-float turnover (negated)
PRIMARY_C = "combo_ab"       # equal-weight combination after unifying score scale
BENCH_REFERENCE = {"reversal5": "A · 5日反转（基准）",
                   "tol20": "B · 换手率因子",
                   "combo_ab": "C · 基准+新因子等权合成"}
FACTOR_NAMES = {"reversal5": "5日反转", "momentum20": "20日动量", "lowvol20": "20日低波动",
                "tol5": "5日平均换手率(负向)", "tol20": "20日平均换手率(负向)",
                "tol60": "60日平均换手率(负向)", "tol120": "120日平均换手率(负向)",
                "tol20_total": "总股本20日换手率(负向)", "toa20": "异常换手率(负向)",
                "tov20": "换手率波动(负向)", "toc5": "换手率条件反转",
                "toc5_hi": "高换手条件反转(反例)", "combo_ab": "基准+新因子等权合成",
                "tol20_resid": "换手率残差(规模/波动正交)"}
PRE_NORMALIZED = {"combo_ab", "tol20_resid"}


# ---------------------------------------------------------------------------
# labels, alignment and coverage
# ---------------------------------------------------------------------------
def add_labels(panel: pd.DataFrame, horizon: int = HORIZON) -> pd.DataFrame:
    df = panel.sort_values(["asset", "date"]).copy()
    grouped = df.groupby("asset")["close_adj"]
    df[f"fwd{horizon}"] = grouped.shift(-horizon) / df["close_adj"] - 1
    df["ret1"] = grouped.pct_change(fill_method=None)
    return df


def build_aligned(panel: pd.DataFrame, a: str = PRIMARY_A, b: str = PRIMARY_B,
                  c: str = PRIMARY_C) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Long table with the three scores, the label and the controls.

    Returns (aligned, common).  ``common`` is the effective sample where A, B,
    C and the 5-day label are all observed; every direct A/B/C statistic in the
    report uses exactly this common sample.
    """
    df = add_labels(panel)
    pieces = {}
    for name, factor in (("zA", a), ("zB", b)):
        pieces[name] = preprocess(panel, factor, pre_normalized=factor in PRE_NORMALIZED)[
            ["date", "asset", "value"]].rename(columns={"value": name})
    pieces["zC"] = preprocess(panel, c, pre_normalized=True)[["date", "asset", "value"]].rename(
        columns={"value": "zC"})
    pieces["zMom"] = preprocess(panel, "momentum20")[["date", "asset", "value"]].rename(
        columns={"value": "zMom"})
    pieces["zLow"] = preprocess(panel, "lowvol20")[["date", "asset", "value"]].rename(
        columns={"value": "zLow"})
    keep = ["date", "asset", "fwd5", "ret1", "tol20", "tol5", "tol60", "tol120",
            "tol20_total", "toa20", "tov20", "toc5", "toc5_hi", "tol20_resid",
            "z_vol20", "z_log_size", "combo_ab"]
    merged = df[["date", "asset", *[k for k in keep
                                    if k in df.columns and k not in ("date", "asset")]]].copy()
    for name, piece in pieces.items():
        merged = merged.merge(piece, on=["date", "asset"], how="left", validate="one_to_one")
    # C is defined as the equally weighted sum of the unified scores.
    merged["zC"] = 0.5 * merged["zA"] + 0.5 * merged["zB"]
    common = merged.dropna(subset=["zA", "zB", "zC", "fwd5"]).copy()
    return merged, common


def coverage_table(panel: pd.DataFrame, factors: list[str]) -> pd.DataFrame:
    """Raw coverage of every factor, independent of the common sample."""
    total = len(panel)
    rows = []
    for factor in factors:
        raw = panel[factor] if factor in panel.columns else pd.Series(np.nan, index=panel.index)
        valid = raw.notna()
        per_day = valid.groupby(panel["date"]).sum()
        rows.append({
            "factor": factor,
            "name": FACTOR_NAMES.get(factor, factor),
            "valid_rows": int(valid.sum()),
            "rows": total,
            "coverage": float(valid.mean()),
            "first_date": str(panel.loc[valid, "date"].min().date()) if valid.any() else "",
            "days_with_5plus": int((per_day >= 5).sum()),
            "trading_days": int(panel["date"].nunique()),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# inference helpers
# ---------------------------------------------------------------------------
def nw_tstat(series, lag: int = HORIZON) -> float:
    """Newey-West t-stat for a mean; overlapping 5-day labels need lag >= 4."""
    values = pd.Series(series).dropna().to_numpy(float)
    n = len(values)
    if n < 3:
        return float("nan")
    mean = values.mean()
    error = values - mean
    variance = error @ error / n
    for offset in range(1, min(lag, n - 1) + 1):
        variance += 2 * (1 - offset / (lag + 1)) * (error[offset:] @ error[:-offset]) / n
    return float(mean / np.sqrt(variance / n)) if variance > 0 else float("nan")


def _safe_corr(cov: pd.Series, var_x: pd.Series, var_y: pd.Series) -> pd.Series:
    denominator = np.sqrt(var_x * var_y)
    ratio = cov / denominator.where(denominator > 0)
    return ratio.replace([np.inf, -np.inf], np.nan)


def ic_table(frame: pd.DataFrame, column: str, label: str = "fwd5",
             min_assets: int = 6) -> pd.DataFrame:
    """Vectorised daily cross-sectional Pearson/Spearman IC (same rules as P1)."""
    if column not in frame or label not in frame:
        return pd.DataFrame(columns=["date", "ic", "rank_ic", "n"])
    sample = frame[["date", column, label]].dropna()
    if sample.empty:
        return pd.DataFrame(columns=["date", "ic", "rank_ic", "n"])
    counts = sample.groupby("date")[column].transform("size")
    unique = sample.groupby("date")[column].transform("nunique")
    sample = sample[(counts >= min_assets) & (unique > 3)]
    if sample.empty:
        return pd.DataFrame(columns=["date", "ic", "rank_ic", "n"])
    grouped = sample.groupby("date")
    x = sample[column] - grouped[column].transform("mean")
    y = sample[label] - grouped[label].transform("mean")
    covariance = (x * y).groupby(sample["date"]).sum()
    variance_x = (x * x).groupby(sample["date"]).sum()
    variance_y = (y * y).groupby(sample["date"]).sum()
    ic = _safe_corr(covariance, variance_x, variance_y)

    ranked_x = grouped[column].rank()
    ranked_y = grouped[label].rank()
    rank_x = ranked_x - ranked_x.groupby(sample["date"]).transform("mean")
    rank_y = ranked_y - ranked_y.groupby(sample["date"]).transform("mean")
    rank_covariance = (rank_x * rank_y).groupby(sample["date"]).sum()
    rank_variance_x = (rank_x * rank_x).groupby(sample["date"]).sum()
    rank_variance_y = (rank_y * rank_y).groupby(sample["date"]).sum()
    rank_ic = _safe_corr(rank_covariance, rank_variance_x, rank_variance_y)
    sizes = grouped.size()
    return pd.DataFrame({"date": ic.index, "ic": ic.to_numpy(),
                         "rank_ic": rank_ic.reindex(ic.index).to_numpy(),
                         "n": sizes.reindex(ic.index).to_numpy()})


def summarize_ic(ic: pd.DataFrame) -> dict:
    if ic.empty:
        return {"days": 0, "ic_mean": np.nan, "ic_std": np.nan, "icir": np.nan,
                "ic_nw_t": np.nan, "rank_ic_mean": np.nan, "rank_ic_std": np.nan,
                "rank_icir": np.nan, "rank_ic_nw_t": np.nan, "avg_assets": np.nan}
    ic_std = float(ic["ic"].std(ddof=1))
    rank_std = float(ic["rank_ic"].std(ddof=1))
    return {
        "days": int(len(ic)),
        "ic_mean": float(ic["ic"].mean()),
        "ic_std": ic_std,
        "icir": float(ic["ic"].mean() / ic_std) if ic_std > 0 else np.nan,
        "ic_nw_t": nw_tstat(ic["ic"]),
        "rank_ic_mean": float(ic["rank_ic"].mean()),
        "rank_ic_std": rank_std,
        "rank_icir": float(ic["rank_ic"].mean() / rank_std) if rank_std > 0 else np.nan,
        "rank_ic_nw_t": nw_tstat(ic["rank_ic"]),
        "avg_assets": float(ic["n"].mean()),
    }


def quintile_table(frame: pd.DataFrame, column: str, label: str = "fwd5",
                   groups: int = 5, min_assets: int = 10) -> pd.DataFrame:
    """Vectorised daily quintile buckets; ordering matches P1 (value, then asset)."""
    columns = ["date", "group", "return", "n"]
    if column not in frame or label not in frame:
        return pd.DataFrame(columns=columns)
    sample = frame[["date", "asset", column, label]].dropna()
    if sample.empty:
        return pd.DataFrame(columns=columns)
    sample = sample.sort_values(["date", column, "asset"])
    day_count = sample.groupby("date")[column].transform("size")
    sample = sample[day_count >= min_assets]
    if sample.empty:
        return pd.DataFrame(columns=columns)
    sample = sample.assign(position=sample.groupby("date").cumcount(),
                           day_n=sample.groupby("date")[column].transform("size"))
    sample = sample.assign(group=np.floor(sample["position"] * groups / sample["day_n"]).astype(int) + 1)
    grouped = sample.groupby(["date", "group"])
    result = grouped[label].mean().rename("return").reset_index()
    result["n"] = grouped.size().to_numpy()
    return result[columns]


def quintile_summary(quintiles: pd.DataFrame, groups: int = 5) -> dict:
    if quintiles.empty:
        return {"q5_minus_q1": np.nan, "spread_nw_t": np.nan, "days": 0, "group_returns": {}}
    pivot = quintiles.pivot_table(index="date", columns="group", values="return")
    pivot = pivot.dropna()
    if pivot.empty or groups not in pivot or 1 not in pivot:
        return {"q5_minus_q1": np.nan, "spread_nw_t": np.nan, "days": 0, "group_returns": {}}
    spread = pivot[groups] - pivot[1]
    return {"q5_minus_q1": float(spread.mean()), "spread_nw_t": nw_tstat(spread),
            "days": int(len(spread)),
            "group_returns": {int(k): float(v) for k, v in
                              quintiles.groupby("group")["return"].mean().items()}}


# ---------------------------------------------------------------------------
# backtests
# ---------------------------------------------------------------------------
_BACKTEST_CACHE: dict[tuple, tuple] = {}


def run_backtest(panel: pd.DataFrame, factor: str, start: str | None = None,
                 end: str | None = None, top_n: int = 5, buy_bps: float = 10,
                 sell_bps: float = 12) -> tuple[pd.DataFrame, pd.DataFrame, dict, Config]:
    key = (id(panel), factor, start, end, top_n, buy_bps, sell_bps)
    if key in _BACKTEST_CACHE:
        return _BACKTEST_CACHE[key]
    config = Config(factor=factor, pre_normalized=factor in PRE_NORMALIZED,
                    rebalance=5, top_n=top_n, buy_bps=buy_bps, sell_bps=sell_bps,
                    start=start, end=end)
    ledger, trades, _ = backtest(panel, config)
    result = (ledger, trades, metrics(ledger), config)
    _BACKTEST_CACHE[key] = result
    return result


def abc_backtests(panel: pd.DataFrame, start: str, end: str,
                  factors: tuple[str, ...] = (PRIMARY_A, PRIMARY_B, PRIMARY_C),
                  **kwargs) -> dict:
    return {factor: run_backtest(panel, factor, start=start, end=end, **kwargs)
            for factor in factors}


def metrics_table(results: dict, labels: dict | None = None) -> pd.DataFrame:
    rows = []
    for factor, (_, _, stat, _) in results.items():
        rows.append({
            "variant": factor,
            "label": (labels or BENCH_REFERENCE).get(factor, FACTOR_NAMES.get(factor, factor)),
            "total_return": stat.get("total_return", np.nan),
            "annual_return": stat.get("annual_return", np.nan),
            "annual_volatility": stat.get("annual_volatility", np.nan),
            "sharpe": stat.get("sharpe", np.nan),
            "max_drawdown": stat.get("max_drawdown", np.nan),
            "avg_daily_turnover": stat.get("avg_daily_turnover", np.nan),
            "total_cost": stat.get("total_cost", np.nan),
            "cost_ratio": stat.get("cost_ratio", np.nan),
            "trades": stat.get("trades", np.nan),
        })
    return pd.DataFrame(rows)


def common_window(aligned: pd.DataFrame, min_assets: int = 6) -> tuple[str, str]:
    counts = aligned.dropna(subset=["zA", "zB"]).groupby("date").size()
    valid = counts[counts >= min_assets].index
    if len(valid) < 10:
        raise ValueError("共同有效样本不足。")
    return str(valid.min().date()), str(aligned["date"].max().date())


# ---------------------------------------------------------------------------
# correlation and incremental diagnostics
# ---------------------------------------------------------------------------
def correlation_table(common: pd.DataFrame, min_assets: int = 6) -> pd.DataFrame:
    columns = ["date", "pearson", "spearman", "n"]
    sample = common[["date", "zA", "zB"]].dropna()
    if sample.empty:
        return pd.DataFrame(columns=columns)
    counts = sample.groupby("date")["zA"].transform("size")
    sample = sample[counts >= min_assets]
    if sample.empty:
        return pd.DataFrame(columns=columns)
    grouped = sample.groupby("date")
    x = sample["zA"] - grouped["zA"].transform("mean")
    y = sample["zB"] - grouped["zB"].transform("mean")
    covariance = (x * y).groupby(sample["date"]).sum()
    variance_x = (x * x).groupby(sample["date"]).sum()
    variance_y = (y * y).groupby(sample["date"]).sum()
    pearson = _safe_corr(covariance, variance_x, variance_y)

    ranked_x = grouped["zA"].rank()
    ranked_y = grouped["zB"].rank()
    rank_x = ranked_x - ranked_x.groupby(sample["date"]).transform("mean")
    rank_y = ranked_y - ranked_y.groupby(sample["date"]).transform("mean")
    rank_covariance = (rank_x * rank_y).groupby(sample["date"]).sum()
    rank_variance_x = (rank_x * rank_x).groupby(sample["date"]).sum()
    rank_variance_y = (rank_y * rank_y).groupby(sample["date"]).sum()
    spearman = _safe_corr(rank_covariance, rank_variance_x, rank_variance_y)
    sizes = grouped.size()
    return pd.DataFrame({"date": pearson.index, "pearson": pearson.to_numpy(),
                         "spearman": spearman.reindex(pearson.index).to_numpy(),
                         "n": sizes.reindex(pearson.index).to_numpy()})


def correlation_summary(corr: pd.DataFrame) -> dict:
    if corr.empty:
        return {}
    yearly = (corr.assign(year=corr["date"].dt.year)
              .groupby("year")[["pearson", "spearman"]].mean())
    return {
        "pearson_mean": float(corr["pearson"].mean()),
        "spearman_mean": float(corr["spearman"].mean()),
        "pearson_std": float(corr["pearson"].std(ddof=1)),
        "min": float(corr["spearman"].min()),
        "max": float(corr["spearman"].max()),
        "positive_share": float((corr["spearman"] > 0).mean()),
        "high_corr_share": float((corr["spearman"].abs() > 0.5).mean()),
        "days": int(len(corr)),
        "yearly": {int(k): float(v) for k, v in yearly["spearman"].items()},
    }


def residual_diagnostics(common: pd.DataFrame, min_assets: int = 8) -> tuple[pd.DataFrame, dict]:
    """Daily cross-sectional regression zB = a + b*zA + e; IC/rank-IC of e."""
    columns = ["date", "beta_on_A", "r2", "resid_ic", "resid_rank_ic",
               "raw_ic", "raw_rank_ic", "n"]
    sample = common[["date", "zA", "zB", "fwd5"]].dropna()
    if sample.empty:
        return pd.DataFrame(columns=columns), {}
    counts = sample.groupby("date")["zA"].transform("size")
    sample = sample[counts >= min_assets]
    if sample.empty:
        return pd.DataFrame(columns=columns), {}

    grouped = sample.groupby("date")
    mean_a = grouped["zA"].transform("mean")
    mean_b = grouped["zB"].transform("mean")
    centered_a = sample["zA"] - mean_a
    centered_b = sample["zB"] - mean_b
    variance_a = (centered_a * centered_a).groupby(sample["date"]).sum()
    covariance = (centered_a * centered_b).groupby(sample["date"]).sum()
    beta = covariance / variance_a.where(variance_a > 0)
    mean_a_by_date = grouped["zA"].mean()
    mean_b_by_date = grouped["zB"].mean()
    intercept = mean_b_by_date - beta * mean_a_by_date
    residual = (sample["zB"] - sample["date"].map(intercept)
                - sample["date"].map(beta) * sample["zA"])
    sample = sample.assign(residual=residual)
    variance_b = (centered_b * centered_b).groupby(sample["date"]).sum()
    residual_variance = (residual * residual).groupby(sample["date"]).sum()
    r2 = 1 - residual_variance / variance_b.where(variance_b > 0)

    raw_ic = ic_table(sample, "zB").set_index("date")
    residual_ic = ic_table(sample, "residual").set_index("date")
    frame = pd.DataFrame({
        "date": beta.index,
        "beta_on_A": beta.to_numpy(),
        "r2": r2.reindex(beta.index).to_numpy(),
        "resid_ic": residual_ic["ic"].reindex(beta.index).to_numpy(),
        "resid_rank_ic": residual_ic["rank_ic"].reindex(beta.index).to_numpy(),
        "raw_ic": raw_ic["ic"].reindex(beta.index).to_numpy(),
        "raw_rank_ic": raw_ic["rank_ic"].reindex(beta.index).to_numpy(),
        "n": grouped.size().reindex(beta.index).to_numpy(),
    })
    summary = {
        "resid_ic_mean": float(frame["resid_ic"].mean()),
        "resid_ic_nw_t": nw_tstat(frame["resid_ic"]),
        "resid_rank_ic_mean": float(frame["resid_rank_ic"].mean()),
        "resid_rank_ic_nw_t": nw_tstat(frame["resid_rank_ic"]),
        "raw_ic_mean": float(frame["raw_ic"].mean()),
        "raw_rank_ic_mean": float(frame["raw_rank_ic"].mean()),
        "beta_on_A_mean": float(frame["beta_on_A"].mean()),
        "avg_r2": float(frame["r2"].mean()),
        "days": int(len(frame)),
        "note": "残差只剔除与基准的线性暴露；残差 IC 是本报告的增量检验之一。",
    }
    return frame, summary


def fama_macbeth(common: pd.DataFrame, specs: dict[str, list[str]],
                 label: str = "fwd5", min_assets: int = 8) -> dict:
    output: dict[str, dict] = {}
    for name, controls in specs.items():
        rows = []
        for date, day in common.groupby("date"):
            sample = day[[label, *controls]].dropna()
            if len(sample) < min_assets:
                continue
            matrix = np.column_stack([np.ones(len(sample))] +
                                     [sample[column].to_numpy(float) for column in controls])
            if np.linalg.matrix_rank(matrix) < matrix.shape[1]:
                continue
            beta, *_ = np.linalg.lstsq(matrix, sample[label].to_numpy(float), rcond=None)
            fitted = matrix @ beta
            ss_res = float(((sample[label] - fitted) ** 2).sum())
            ss_tot = float(((sample[label] - sample[label].mean()) ** 2).sum())
            rows.append({**dict(zip(["const", *controls], [float(b) for b in beta])),
                         "r2": 1 - ss_res / ss_tot if ss_tot > 0 else np.nan})
        frame = pd.DataFrame(rows)
        terms = []
        for term in ["const", *controls]:
            terms.append({"term": term,
                          "mean": float(frame[term].mean()) if term in frame else np.nan,
                          "nw_t": nw_tstat(frame[term]) if term in frame else np.nan,
                          "positive_share": float((frame[term] > 0).mean()) if term in frame else np.nan})
        output[name] = {"days": int(len(frame)),
                        "avg_r2": float(frame["r2"].mean()) if not frame.empty else np.nan,
                        "terms": pd.DataFrame(terms)}
    return output


# ---------------------------------------------------------------------------
# robustness helpers
# ---------------------------------------------------------------------------
def period_bounds(aligned: pd.DataFrame) -> dict[str, tuple[str, str]]:
    years = sorted(aligned["date"].dt.year.unique())
    periods = {"开发区间": (str(aligned["date"].min().date()), DEV_END),
               "留出区间": (HOLDOUT_START, str(aligned["date"].max().date()))}
    for year in years:
        periods[f"{year}年"] = (f"{year}-01-01", f"{year}-12-31")
    return periods


def factor_score(panel: pd.DataFrame, factor: str) -> pd.DataFrame:
    return preprocess(panel, factor, pre_normalized=factor in PRE_NORMALIZED)[
        ["date", "asset", "value"]].rename(columns={"value": "score"})


def period_analysis(panel: pd.DataFrame, aligned: pd.DataFrame,
                    periods: dict[str, tuple[str, str]],
                    backtest_factors: tuple[str, ...] = (PRIMARY_A, PRIMARY_B, PRIMARY_C),
                    ic_factors: tuple[str, ...] = (PRIMARY_A, PRIMARY_B, PRIMARY_C),
                    cost: tuple[float, float] = (10, 12),
                    backtest_periods: tuple[str, ...] = ("开发区间", "留出区间")) -> pd.DataFrame:
    """One row per (period, variant): IC diagnostics *and* net backtest metrics."""
    labels = add_labels(panel)[["date", "asset", "fwd5"]]
    all_factors = tuple(dict.fromkeys([*ic_factors, *backtest_factors]))
    scores = {factor: preprocess(panel, factor, pre_normalized=factor in PRE_NORMALIZED)[
        ["date", "asset", "value"]].rename(columns={"value": factor})
        for factor in all_factors}
    rows = []
    for period, (start, end) in periods.items():
        base = labels[(labels["date"] >= start) & (labels["date"] <= end)]
        for factor in all_factors:
            frame = base.merge(scores[factor], on=["date", "asset"], how="inner")
            ic = summarize_ic(ic_table(frame, factor))
            spread = quintile_summary(quintile_table(frame, factor))
            row = {"period": period, "variant": factor,
                   "label": BENCH_REFERENCE.get(factor, FACTOR_NAMES.get(factor, factor)),
                   "ic_mean": ic["ic_mean"], "rank_ic_mean": ic["rank_ic_mean"],
                   "ic_nw_t": ic["ic_nw_t"], "rank_ic_nw_t": ic["rank_ic_nw_t"],
                   "q5_minus_q1": spread["q5_minus_q1"], "spread_nw_t": spread["spread_nw_t"],
                   "days": ic["days"]}
            if factor in backtest_factors and period in backtest_periods:
                try:
                    _, _, stat, _ = run_backtest(panel, factor, start=start, end=end,
                                                 buy_bps=cost[0], sell_bps=cost[1])
                    row.update({"annual_return": stat.get("annual_return"),
                                "sharpe": stat.get("sharpe"),
                                "max_drawdown": stat.get("max_drawdown"),
                                "avg_daily_turnover": stat.get("avg_daily_turnover"),
                                "cost_ratio": stat.get("cost_ratio")})
                except ValueError:
                    pass
            rows.append(row)
    return pd.DataFrame(rows)


def cost_sensitivity(panel: pd.DataFrame, start: str, end: str,
                     factors: tuple[str, ...] = (PRIMARY_A, PRIMARY_B, PRIMARY_C),
                     scenarios: dict[str, tuple[float, float]] | None = None) -> pd.DataFrame:
    scenarios = scenarios or {"0 bp": (0, 0), "10/12 bp": (10, 12), "30/30 bp": (30, 30)}
    rows = []
    for factor in factors:
        for label, (buy, sell) in scenarios.items():
            _, _, stat, _ = run_backtest(panel, factor, start=start, end=end,
                                         buy_bps=buy, sell_bps=sell)
            rows.append({"variant": factor,
                         "label": BENCH_REFERENCE.get(factor, FACTOR_NAMES.get(factor, factor)),
                         "cost_scenario": label,
                         "total_return": stat["total_return"],
                         "annual_return": stat["annual_return"],
                         "annual_volatility": stat["annual_volatility"],
                         "sharpe": stat["sharpe"],
                         "max_drawdown": stat["max_drawdown"],
                         "avg_daily_turnover": stat["avg_daily_turnover"],
                         "total_cost": stat["total_cost"]})
    return pd.DataFrame(rows)


def market_state(panel: pd.DataFrame) -> pd.Series:
    close = panel.pivot_table(index="date", columns="asset", values="close_adj")
    equal_weight = close.pct_change(fill_method=None).mean(axis=1)
    return (equal_weight.rolling(20, min_periods=20).sum() > 0).map({True: "上涨", False: "下跌"})


def state_analysis(panel: pd.DataFrame, aligned: pd.DataFrame,
                   ledgers: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    state = market_state(panel)
    labels = add_labels(panel)[["date", "asset", "fwd5"]].merge(
        state.rename("state"), left_on="date", right_index=True, how="left")
    rows = []
    scores = {factor: preprocess(panel, factor, pre_normalized=factor in PRE_NORMALIZED)[
        ["date", "asset", "value"]].rename(columns={"value": factor})
        for factor in (PRIMARY_A, PRIMARY_B, PRIMARY_C)}
    for factor, score in scores.items():
        frame = labels.merge(score, on=["date", "asset"], how="inner").dropna(subset=["state"])
        for name, subset in frame.groupby("state"):
            ic = summarize_ic(ic_table(subset, factor))
            spread = quintile_summary(quintile_table(subset, factor))
            rows.append({"variant": factor, "label": BENCH_REFERENCE.get(factor, factor),
                         "state": name, "ic_mean": ic["ic_mean"],
                         "rank_ic_mean": ic["rank_ic_mean"], "ic_nw_t": ic["ic_nw_t"],
                         "q5_minus_q1": spread["q5_minus_q1"],
                         "spread_nw_t": spread["spread_nw_t"], "days": ic["days"]})
    ic_frame = pd.DataFrame(rows)

    perf = []
    for factor, ledger in ledgers.items():
        joined = ledger.merge(state.rename("state"), left_on="date", right_index=True, how="left")
        for name, subset in joined.dropna(subset=["state"]).groupby("state"):
            returns = subset["return"]
            volatility = float(returns.std(ddof=1)) if len(returns) > 1 else np.nan
            perf.append({"variant": factor, "label": BENCH_REFERENCE.get(factor, factor),
                         "state": name, "days": int(len(subset)),
                         "annual_return": float(returns.mean() * 252) if len(returns) else np.nan,
                         "annual_volatility": float(volatility * np.sqrt(252)) if volatility == volatility else np.nan,
                         "sharpe": float(returns.mean() / volatility * np.sqrt(252))
                         if volatility and volatility > 0 else np.nan,
                         "total_return_share": float((1 + returns).prod() - 1)})
    return ic_frame, pd.DataFrame(perf)


def window_sensitivity(panel: pd.DataFrame, windows: dict[str, str] | None = None) -> pd.DataFrame:
    windows = windows or {"5日": "tol5", "20日": "tol20", "60日": "tol60",
                          "120日": "tol120", "总股本20日": "tol20_total"}
    labels = add_labels(panel)[["date", "asset", "fwd5"]]
    rows = []
    for name, factor in windows.items():
        score = preprocess(panel, factor)[["date", "asset", "value"]].rename(columns={"value": factor})
        frame = labels.merge(score, on=["date", "asset"], how="inner")
        for period, (start, end) in {"全样本": (None, None),
                                     "开发区间": (None, DEV_END),
                                     "留出区间": (HOLDOUT_START, None)}.items():
            subset = frame
            if start:
                subset = subset[subset["date"] >= start]
            if end:
                subset = subset[subset["date"] <= end]
            ic = summarize_ic(ic_table(subset, factor))
            spread = quintile_summary(quintile_table(subset, factor))
            rows.append({"window": name, "factor": factor, "period": period,
                         "ic_mean": ic["ic_mean"], "rank_ic_mean": ic["rank_ic_mean"],
                         "rank_ic_nw_t": ic["rank_ic_nw_t"],
                         "q5_minus_q1": spread["q5_minus_q1"],
                         "spread_nw_t": spread["spread_nw_t"], "days": ic["days"]})
    return pd.DataFrame(rows)


def size_group_analysis(common: pd.DataFrame) -> pd.DataFrame:
    """Does the factor work only inside a size bucket? (asset-state robustness)"""
    frame = common.copy()
    frame["size_group"] = frame.groupby("date")["z_log_size"].transform(
        lambda s: pd.qcut(s.rank(method="first"), 3, labels=["小市值", "中市值", "大市值"]))
    rows = []
    for name, subset in frame.groupby("size_group", observed=True):
        ic = summarize_ic(ic_table(subset, "zB"))
        spread = quintile_summary(quintile_table(subset, "zB", min_assets=6), groups=3)
        rows.append({"size_group": name, "ic_mean": ic["ic_mean"],
                     "rank_ic_mean": ic["rank_ic_mean"], "rank_ic_nw_t": ic["rank_ic_nw_t"],
                     "q3_minus_q1": spread["q5_minus_q1"], "days": ic["days"]})
    return pd.DataFrame(rows)
